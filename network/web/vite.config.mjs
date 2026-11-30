
import { defineConfig } from "vite";
import { fileURLToPath } from "node:url";

export default defineConfig({
    // Use relative paths so the app can load from APK assets.
    base: "./",

    build: {
        outDir: "dist",
        emptyOutDir: true,

        // Build separate entry points for Android and desktop.
        rollupOptions: {
            input: {
                android: fileURLToPath(
                    new URL("./index.android.html", import.meta.url)
                ),
                browser: fileURLToPath(
                    new URL("./index.browser.html", import.meta.url)
                )
            }
        }
    }
});
