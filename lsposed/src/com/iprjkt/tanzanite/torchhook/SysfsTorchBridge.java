package com.iprjkt.tanzanite.torchhook;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class SysfsTorchBridge {
    public static final String SYSFS_PATH = "/sys/devices/platform/flashlights_mt6789/mt6789_flash";
    public static final int MAX_LOGICAL_STRENGTH = 100;
    public static final int MIN_SYSFS_LEVEL = 1;
    public static final int MAX_SYSFS_LEVEL = 12;

    private static final File DEFAULT_NODE = new File(SYSFS_PATH);

    private SysfsTorchBridge() {}

    public static boolean isAvailable() {
        return isAvailable(DEFAULT_NODE);
    }

    public static boolean isAvailable(File node) {
        return node != null && node.exists();
    }

    /**
     * Maps HyperOS/Camera2 logical torch strength (1..100) to patched mt6789_flash
     * sysfs levels (1..12 = 30..410 mA). Non-positive values map to 0 (off).
     */
    public static int strengthToSysfsLevel(int strength) {
        if (strength <= 0) {
            return 0;
        }
        int clamped = clampStrength(strength);
        int level = Math.round(MIN_SYSFS_LEVEL
                + ((clamped - 1) * (float) (MAX_SYSFS_LEVEL - MIN_SYSFS_LEVEL))
                / (float) (MAX_LOGICAL_STRENGTH - 1));
        if (level < MIN_SYSFS_LEVEL) {
            return MIN_SYSFS_LEVEL;
        }
        if (level > MAX_SYSFS_LEVEL) {
            return MAX_SYSFS_LEVEL;
        }
        return level;
    }

    public static int clampStrength(int strength) {
        if (strength < 1) {
            return 1;
        }
        if (strength > MAX_LOGICAL_STRENGTH) {
            return MAX_LOGICAL_STRENGTH;
        }
        return strength;
    }

    /**
     * Converts Settings.Global "mi_flashlight_strength" (0.01f..1.0f) to 1..100.
     */
    public static int logicFractionToStrength(float fraction) {
        if (Float.isNaN(fraction) || fraction <= 0.0f) {
            return MAX_LOGICAL_STRENGTH;
        }
        float clamped = Math.max(0.01f, Math.min(1.0f, fraction));
        return clampStrength(Math.round(clamped * MAX_LOGICAL_STRENGTH));
    }

    public static void writeLevel(int level) throws IOException {
        writeLevel(DEFAULT_NODE, level);
    }

    public static void writeLevel(File node, int level) throws IOException {
        if (level < 0 || level > MAX_SYSFS_LEVEL) {
            throw new IllegalArgumentException("Invalid sysfs torch level: " + level);
        }
        byte[] payload = (level + "\n").getBytes(StandardCharsets.US_ASCII);
        try (FileOutputStream out = new FileOutputStream(node)) {
            out.write(payload);
            out.flush();
        }
    }

    public static int readLevel(File node) throws IOException {
        byte[] buf = new byte[32];
        int n;
        try (FileInputStream in = new FileInputStream(node)) {
            n = in.read(buf);
        }
        if (n <= 0) {
            return -1;
        }
        String text = new String(buf, 0, n, StandardCharsets.US_ASCII).trim();
        return Integer.parseInt(text);
    }
}
