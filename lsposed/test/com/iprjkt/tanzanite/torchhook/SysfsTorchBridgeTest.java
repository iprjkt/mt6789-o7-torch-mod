package com.iprjkt.tanzanite.torchhook;

import java.io.File;
import java.nio.file.Files;

public final class SysfsTorchBridgeTest {
    private static void assertEq(int expected, int actual, String label) {
        if (expected != actual) {
            throw new AssertionError(label + ": expected=" + expected + " actual=" + actual);
        }
    }

    private static void assertTrue(boolean cond, String label) {
        if (!cond) {
            throw new AssertionError("Expected true: " + label);
        }
    }

    public static void main(String[] args) throws Exception {
        // Off / non-positive strengths
        assertEq(0, SysfsTorchBridge.strengthToSysfsLevel(0), "strength 0");
        assertEq(0, SysfsTorchBridge.strengthToSysfsLevel(-5), "strength -5");

        // Endpoints and midpoint
        assertEq(1, SysfsTorchBridge.strengthToSysfsLevel(1), "strength 1");
        assertEq(6, SysfsTorchBridge.strengthToSysfsLevel(50), "strength 50");
        assertEq(12, SysfsTorchBridge.strengthToSysfsLevel(100), "strength 100");
        assertEq(12, SysfsTorchBridge.strengthToSysfsLevel(150), "strength >100 clamped");

        // Monotonic and covers every level 1..12
        boolean[] seen = new boolean[13];
        int prev = 0;
        for (int s = 1; s <= 100; s++) {
            int lvl = SysfsTorchBridge.strengthToSysfsLevel(s);
            assertTrue(lvl >= 1 && lvl <= 12, "level range at s=" + s);
            assertTrue(lvl >= prev, "monotonic at s=" + s + " prev=" + prev + " lvl=" + lvl);
            seen[lvl] = true;
            prev = lvl;
        }
        for (int lvl = 1; lvl <= 12; lvl++) {
            assertTrue(seen[lvl], "level " + lvl + " must be reachable");
        }

        // Logic fraction conversion
        assertEq(1, SysfsTorchBridge.logicFractionToStrength(0.01f), "frac 0.01");
        assertEq(50, SysfsTorchBridge.logicFractionToStrength(0.5f), "frac 0.5");
        assertEq(100, SysfsTorchBridge.logicFractionToStrength(1.0f), "frac 1.0");
        assertEq(100, SysfsTorchBridge.logicFractionToStrength(Float.NaN), "frac NaN");

        // File read/write
        File tmp = Files.createTempFile("mt6789_flash_test_", ".tmp").toFile();
        try {
            assertTrue(SysfsTorchBridge.isAvailable(tmp), "tmp exists");
            for (int lvl = 0; lvl <= 12; lvl++) {
                SysfsTorchBridge.writeLevel(tmp, lvl);
                assertEq(lvl, SysfsTorchBridge.readLevel(tmp), "roundtrip lvl=" + lvl);
            }
            boolean threw = false;
            try {
                SysfsTorchBridge.writeLevel(tmp, 13);
            } catch (IllegalArgumentException e) {
                threw = true;
            }
            assertTrue(threw, "level 13 must throw");
        } finally {
            tmp.delete();
        }

        System.out.println("ALL SysfsTorchBridgeTest PASSED");
    }
}
