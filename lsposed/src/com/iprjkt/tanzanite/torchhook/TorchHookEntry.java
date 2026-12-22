package com.iprjkt.tanzanite.torchhook;

import android.app.Application;
import android.content.ContentResolver;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.os.Handler;
import android.os.HandlerThread;
import android.provider.Settings;
import android.util.Log;

import java.io.IOException;
import java.lang.reflect.Method;

import de.robv.android.xposed.IXposedHookLoadPackage;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

public final class TorchHookEntry implements IXposedHookLoadPackage {
    private static final String TAG = "TanzaniteTorchHook";
    private static final String PKG_PLUGIN = "miui.systemui.plugin";
    private static final String PKG_SYSTEMUI = "com.android.systemui";
    private static final String SETTING_STRENGTH = "mi_flashlight_strength";

    private static final Object LOCK = new Object();
    private static final ThreadLocal<Boolean> INTERNAL_SET_TORCH = new ThreadLocal<>();

    private static boolean sCallbackRegistered = false;
    private static boolean sTorchActive = false;
    private static String sActiveCameraId = null;
    private static int sLastSysfsLevel = 0;
    private static int sLastStrength = SysfsTorchBridge.MAX_LOGICAL_STRENGTH;

    @Override
    public void handleLoadPackage(XC_LoadPackage.LoadPackageParam lpparam) {
        String pkg = lpparam.packageName;
        if (!PKG_PLUGIN.equals(pkg) && !PKG_SYSTEMUI.equals(pkg)) {
            return;
        }
        if (!SysfsTorchBridge.isAvailable()) {
            log("Sysfs node missing (" + SysfsTorchBridge.SYSFS_PATH + "), skipping hooks in "
                    + pkg + " (" + lpparam.processName + ")");
            return;
        }

        log("Installing hooks in pkg=" + pkg + " proc=" + lpparam.processName);
        hookCameraCharacteristics();
        hookCameraManager();
    }

    private static void hookCameraCharacteristics() {
        XposedHelpers.findAndHookMethod(
                CameraCharacteristics.class,
                "get",
                CameraCharacteristics.Key.class,
                new XC_MethodHook() {
                    @Override
                    protected void afterHookedMethod(MethodHookParam param) {
                        Object key = param.args[0];
                        if (!CameraCharacteristics.FLASH_INFO_STRENGTH_MAXIMUM_LEVEL.equals(key)) {
                            return;
                        }
                        Object result = param.getResult();
                        if (result instanceof Integer && ((Integer) result) <= 1) {
                            param.setResult(SysfsTorchBridge.MAX_LOGICAL_STRENGTH);
                        }
                    }
                });
    }

    private static void hookCameraManager() {
        XposedHelpers.findAndHookMethod(
                CameraManager.class,
                "turnOnTorchWithStrengthLevel",
                String.class,
                int.class,
                new XC_MethodHook() {
                    @Override
                    protected void beforeHookedMethod(MethodHookParam param) {
                        CameraManager cm = (CameraManager) param.thisObject;
                        String cameraId = (String) param.args[0];
                        int strength = (Integer) param.args[1];
                        if (cameraId == null || strength <= 0) {
                            return;
                        }

                        ensureTorchCallbackRegistered(cm);
                        int clampedStrength = SysfsTorchBridge.clampStrength(strength);
                        int level = SysfsTorchBridge.strengthToSysfsLevel(clampedStrength);

                        synchronized (LOCK) {
                            boolean needEnableCamera = !sTorchActive || !cameraId.equals(sActiveCameraId);
                            if (needEnableCamera) {
                                INTERNAL_SET_TORCH.set(Boolean.TRUE);
                                try {
                                    cm.setTorchMode(cameraId, true);
                                } catch (Throwable t) {
                                    log("setTorchMode(" + cameraId + ", true) failed: " + t);
                                    param.setThrowable(t);
                                    return;
                                } finally {
                                    INTERNAL_SET_TORCH.remove();
                                }
                                sTorchActive = true;
                                sActiveCameraId = cameraId;
                                sLastSysfsLevel = -1; // force sysfs write after HAL default enable
                            }

                            if (level != sLastSysfsLevel) {
                                if (writeSysfsSafe(level)) {
                                    sLastSysfsLevel = level;
                                }
                            }
                            sLastStrength = clampedStrength;
                        }

                        param.setResult(null);
                    }
                });

        XposedHelpers.findAndHookMethod(
                CameraManager.class,
                "setTorchMode",
                String.class,
                boolean.class,
                new XC_MethodHook() {
                    @Override
                    protected void afterHookedMethod(MethodHookParam param) {
                        if (Boolean.TRUE.equals(INTERNAL_SET_TORCH.get())) {
                            return;
                        }
                        if (param.hasThrowable()) {
                            return;
                        }
                        CameraManager cm = (CameraManager) param.thisObject;
                        String cameraId = (String) param.args[0];
                        boolean enabled = (Boolean) param.args[1];
                        if (cameraId == null) {
                            return;
                        }

                        ensureTorchCallbackRegistered(cm);

                        synchronized (LOCK) {
                            if (!enabled) {
                                sTorchActive = false;
                                sLastSysfsLevel = 0;
                                writeSysfsSafe(0);
                            } else {
                                sTorchActive = true;
                                sActiveCameraId = cameraId;
                                int savedStrength = readSavedStrengthOrDefault();
                                int level = SysfsTorchBridge.strengthToSysfsLevel(savedStrength);
                                if (writeSysfsSafe(level)) {
                                    sLastSysfsLevel = level;
                                }
                                sLastStrength = savedStrength;
                            }
                        }
                    }
                });

        XposedHelpers.findAndHookMethod(
                CameraManager.class,
                "getTorchStrengthLevel",
                String.class,
                new XC_MethodHook() {
                    @Override
                    protected void beforeHookedMethod(MethodHookParam param) {
                        String cameraId = (String) param.args[0];
                        if (cameraId == null) {
                            return;
                        }
                        synchronized (LOCK) {
                            if (sTorchActive && cameraId.equals(sActiveCameraId)) {
                                param.setResult(sLastStrength);
                            } else {
                                param.setResult(1);
                            }
                        }
                    }
                });
    }

    private static void ensureTorchCallbackRegistered(CameraManager cm) {
        synchronized (LOCK) {
            if (sCallbackRegistered) {
                return;
            }
            sCallbackRegistered = true;
        }
        try {
            HandlerThread ht = new HandlerThread("TanzaniteTorchWatch");
            ht.start();
            Handler handler = new Handler(ht.getLooper());
            cm.registerTorchCallback(new CameraManager.TorchCallback() {
                @Override
                public void onTorchModeChanged(String cameraId, boolean enabled) {
                    synchronized (LOCK) {
                        if (sActiveCameraId != null && !sActiveCameraId.equals(cameraId)) {
                            return;
                        }
                        sTorchActive = enabled;
                        if (!enabled) {
                            sLastSysfsLevel = 0;
                        }
                    }
                }

                @Override
                public void onTorchModeUnavailable(String cameraId) {
                    synchronized (LOCK) {
                        if (sActiveCameraId != null && !sActiveCameraId.equals(cameraId)) {
                            return;
                        }
                        // Camera opened by another client: reset tracking without touching sysfs.
                        sTorchActive = false;
                        sLastSysfsLevel = 0;
                    }
                }
            }, handler);
        } catch (Throwable t) {
            log("Failed to register TorchCallback: " + t);
            synchronized (LOCK) {
                sCallbackRegistered = false;
            }
        }
    }

    private static int readSavedStrengthOrDefault() {
        try {
            Class<?> at = Class.forName("android.app.ActivityThread");
            Method curApp = at.getDeclaredMethod("currentApplication");
            Application app = (Application) curApp.invoke(null);
            if (app != null) {
                ContentResolver cr = app.getContentResolver();
                float frac = Settings.Global.getFloat(cr, SETTING_STRENGTH, -1.0f);
                if (frac > 0.0f) {
                    return SysfsTorchBridge.logicFractionToStrength(frac);
                }
            }
        } catch (Throwable ignored) {
            // Fall back to last known strength.
        }
        return sLastStrength;
    }

    private static boolean writeSysfsSafe(int level) {
        try {
            SysfsTorchBridge.writeLevel(level);
            Log.d(TAG, "wrote sysfs level=" + level);
            return true;
        } catch (IOException e) {
            log("Failed to write sysfs level=" + level + ": " + e);
            return false;
        }
    }

    private static void log(String msg) {
        Log.i(TAG, msg);
        XposedBridge.log(TAG + ": " + msg);
    }
}
