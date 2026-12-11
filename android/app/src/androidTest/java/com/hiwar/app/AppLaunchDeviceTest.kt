package com.hiwar.app

import android.view.WindowManager
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

/** No account or vault setup. Smoke test of the actual packaged activity and JNI. */
@RunWith(AndroidJUnit4::class)
class AppLaunchDeviceTest {
    @Test fun launchesWithProtectedScreenAndNativeEngine() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                assertTrue(activity.window.attributes.flags and WindowManager.LayoutParams.FLAG_SECURE != 0)
                val expectedMode = InstrumentationRegistry.getArguments().getString("hiwarExpectedBuildType") ?: "debug"
                assertTrue(expectedMode in setOf("debug", "release"))
                assertEquals(expectedMode, BuildConfig.BUILD_TYPE)
                assertEquals(expectedMode == "debug", BuildConfig.DEBUG)
                assertEquals(expectedMode == "debug", activity.applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE != 0)
                val expectedArg = requireNotNull(InstrumentationRegistry.getArguments().getString("hiwarExpectedOrigin")) {
                    "Pass hiwarExpectedOrigin via the device test script"
                }
                val expectedOrigin = if (expectedArg == "offline") "" else expectedArg
                val local = expectedOrigin == "https://localhost:8443"
                val label = "[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
                val hosted = Regex("https://(?:$label\\.$label\\.ts\\.net|$label\\.code\\.run|$label\\.onrender\\.com)").matches(expectedOrigin)
                assertTrue("Unsupported expected origin", expectedOrigin.isEmpty() || local || hosted)
                assertEquals(expectedOrigin, BuildConfig.IDENTITY_ORIGIN)
                assertEquals(local || hosted, BuildConfig.OLM_REFERENCE_ENABLED)
                assertEquals(hosted, BuildConfig.INTERNET_PILOT_ENABLED)
                assertTrue(com.hiwar.app.security.NativeRatchetLab.available)
            }
        }
    }
}
