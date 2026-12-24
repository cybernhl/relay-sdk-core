pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { google(); mavenCentral() } }
rootProject.name = "relay-sdk-core"
include(":platform", ":envelope", ":crypto", ":session", ":transport")
