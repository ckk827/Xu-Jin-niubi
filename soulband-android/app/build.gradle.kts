plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
android {
    namespace = "cn.soulband.app"
    compileSdk = 35
    defaultConfig {
        applicationId = "cn.soulband.app"
        minSdk = 29
        targetSdk = 35
        versionCode = 23
        versionName = "0.8.0"
    }
    androidResources {
        noCompress += listOf("wav")
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildTypes { release { isMinifyEnabled = false } }
}
