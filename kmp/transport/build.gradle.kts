plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.kotlin.serialization)
    id("maven-publish")
    // Android target only when SDK present (local JVM build stays SDK-free; CI provides SDK -> AAR)
    if (System.getenv("ANDROID_HOME") != null || System.getenv("ANDROID_SDK_ROOT") != null) {
        alias(libs.plugins.android.library)
    }
}
kotlin {
    jvm()
    if (System.getenv("ANDROID_HOME") != null || System.getenv("ANDROID_SDK_ROOT") != null) {
        androidTarget { publishLibraryVariants("release") }
    }
    iosX64(); iosArm64(); iosSimulatorArm64()
    sourceSets {
        commonMain.dependencies {
            implementation(libs.kotlinx.coroutines.core)
            implementation(libs.kotlinx.serialization.json)
            api(project(":envelope"))
            implementation(libs.ktor.client.core)
        }
        commonTest.dependencies { implementation(kotlin("test")) }
        jvmMain.dependencies {
            implementation(libs.ktor.client.cio)
        }
    }
}
if (System.getenv("ANDROID_HOME") != null || System.getenv("ANDROID_SDK_ROOT") != null) {
    android {
        namespace = "com.cybernhl.relay.transport"
        compileSdk = 34
        defaultConfig { minSdk = 24 }
    }
}
