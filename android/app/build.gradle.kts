plugins {
    id("com.android.application")
    kotlin("android")
    id("org.jetbrains.kotlin.plugin.compose")
}
val identityOrigin = providers.gradleProperty("hiwarIdentityOrigin").orElse("").get()
require(identityOrigin.isEmpty() || identityOrigin.matches(Regex("https://[A-Za-z0-9.-]+(:[0-9]{1,5})?")))
val olmReference = providers.gradleProperty("hiwarOlmReference").orElse("false").get()
require(olmReference in setOf("true", "false"))
val internetPilot = providers.gradleProperty("hiwarInternetPilot").orElse("false").get()
require(internetPilot in setOf("true", "false"))
val tailnetLabel = "[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
val tailnetOrigin = Regex("https://$tailnetLabel\\.$tailnetLabel\\.ts\\.net")
val northflankOrigin = Regex("https://$tailnetLabel\\.code\\.run")
val renderOrigin = Regex("https://$tailnetLabel\\.onrender\\.com")
require(internetPilot == "false" || (olmReference == "true" && identityOrigin.length <= 261 && (tailnetOrigin.matches(identityOrigin) || northflankOrigin.matches(identityOrigin) || renderOrigin.matches(identityOrigin)))) { "Pilot requires explicit HTTPS pilot host and Olm reference enabled" }
require(olmReference == "false" || identityOrigin == "https://localhost:8443" || internetPilot == "true") { "Olm reference requires loopback HTTPS or explicit private internet pilot" }
require(internetPilot == "true" || (!tailnetOrigin.matches(identityOrigin) && !northflankOrigin.matches(identityOrigin) && !renderOrigin.matches(identityOrigin))) { "Pilot origin requires explicit pilot mode" }
android {
    namespace = "com.hiwar.app"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.hiwar.app"
        minSdk = 31
        targetSdk = 35
        ndk { abiFilters += setOf("arm64-v8a", "x86_64") }
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        versionCode = 28
        versionName = "0.3.3-render-aiven-pilot"
        buildConfigField("String", "IDENTITY_ORIGIN", "\"$identityOrigin\"")
        buildConfigField("boolean", "OLM_REFERENCE_ENABLED", olmReference)
        buildConfigField("boolean", "INTERNET_PILOT_ENABLED", internetPilot)
    }
    buildTypes { debug { applicationIdSuffix = ".dev" } }
    buildFeatures { compose = true; buildConfig = true }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}
// No distributable release until authentication, storage and crypto gates pass.
androidComponents { beforeVariants(selector().withBuildType("release")) { it.enable = false } }
dependencies {
    implementation(project(":core"))
    implementation("com.google.zxing:core:3.5.3")
    implementation("net.zetetic:sqlcipher-android:4.10.0@aar")
    implementation("androidx.sqlite:sqlite:2.5.0")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test:core:1.6.1")
    androidTestImplementation("androidx.test:runner:1.6.2")
    implementation(platform("androidx.compose:compose-bom:2024.12.01"))
    implementation("androidx.activity:activity-compose:1.10.0")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-core")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    debugImplementation("androidx.compose.ui:ui-tooling")
}
