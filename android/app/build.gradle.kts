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
// An explicit private-pilot opt-in, not production approval.
val privateRelease = providers.gradleProperty("hiwarPrivateRelease").orElse("false").get()
require(privateRelease in setOf("true", "false"))
val privateReleaseEnabled = privateRelease == "true"
val signingValues = listOf("HIWAR_KEYSTORE_PATH", "HIWAR_KEYSTORE_PASSWORD", "HIWAR_KEY_ALIAS", "HIWAR_KEY_PASSWORD").associateWith { providers.environmentVariable(it).orNull }
fun signingValue(key: String): String = requireNotNull(signingValues[key]) { "Missing $key" }
if (privateReleaseEnabled) {
    require(identityOrigin != "https://localhost:8443") { "Release does not trust localhost test certificates" }
    require(signingValues.values.all { !it.isNullOrBlank() }) { "Private release requires all four signing environment variables" }
    require(file(signingValue("HIWAR_KEYSTORE_PATH")).isFile) { "Release keystore not found" }
}
android {
    namespace = "com.hiwar.app"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.hiwar.app"
        minSdk = 31
        targetSdk = 35
        ndk { abiFilters += setOf("arm64-v8a", "x86_64") }
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        versionCode = 29
        versionName = "0.3.4-private-pilot"
        buildConfigField("String", "IDENTITY_ORIGIN", "\"$identityOrigin\"")
        buildConfigField("boolean", "OLM_REFERENCE_ENABLED", olmReference)
        buildConfigField("boolean", "INTERNET_PILOT_ENABLED", internetPilot)
    }
    signingConfigs {
        if (privateReleaseEnabled) {
            create("privateRelease") {
                storeFile = file(signingValue("HIWAR_KEYSTORE_PATH"))
                storePassword = signingValue("HIWAR_KEYSTORE_PASSWORD")
                keyAlias = signingValue("HIWAR_KEY_ALIAS")
                keyPassword = signingValue("HIWAR_KEY_PASSWORD")
            }
        }
    }
    buildTypes {
        debug { applicationIdSuffix = ".dev" }
        release {
            isDebuggable = false
            // Enable shrinking only after JNI and SQLCipher rules are tested.
            isMinifyEnabled = false
            isShrinkResources = false
            if (privateReleaseEnabled) signingConfig = signingConfigs.getByName("privateRelease")
        }
    }
    testBuildType = if (privateReleaseEnabled) "release" else "debug"
    buildFeatures { compose = true; buildConfig = true }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}
// No default release, and no production approval. Explicit private builds only.
androidComponents { beforeVariants(selector().withBuildType("release")) {
    if (!privateReleaseEnabled) it.enable = false
} }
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
