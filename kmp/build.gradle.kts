plugins {
    alias(libs.plugins.kotlin.multiplatform) apply false
    alias(libs.plugins.kotlin.serialization) apply false
    alias(libs.plugins.android.library) apply false
}
allprojects { group = "com.cybernhl.relay"; version = "0.2.0-SNAPSHOT" }
