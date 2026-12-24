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
        versionCode = 16
        versionName = "0.7.2"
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
