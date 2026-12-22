/** Tailwind konfiguracija za PALLAS.
 *  Build: npx tailwindcss@3.4.17 -c tailwind.config.js -i static/vendor/tailwind.src.css -o static/vendor/tailwind.css --minify
 */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./static/**/*.js",
  ],
  theme: {
    extend: {},
  },
  plugins: [],
};
