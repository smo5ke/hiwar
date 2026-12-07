package com.hiwar.app

import android.view.WindowManager
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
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
                assertTrue(BuildConfig.DEBUG)
                assertEquals(if(BuildConfig.OLM_REFERENCE_ENABLED) "https://localhost:8443" else "", BuildConfig.IDENTITY_ORIGIN)
                assertTrue(com.hiwar.app.security.NativeRatchetLab.available)
            }
        }
    }
}
