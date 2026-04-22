module.exports = {
  content: [
    "./templates/**/*.html",
    "./accounts/**/*.py",
    "./booking/**/*.py",
    "./core/**/*.py",
    "./rooms/**/*.py",
  ],
  prefix: "tw-",
  corePlugins: {
    preflight: false,
  },
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "Poppins", "system-ui", "sans-serif"],
        display: ["Poppins", "Inter", "sans-serif"],
      },
      colors: {
        brand: {
          50: "#eef2ff",
          100: "#e0e7ff",
          500: "#6366f1",
          600: "#4f46e5",
          700: "#4338ca",
          900: "#1e1b4b",
        },
      },
      boxShadow: {
        soft: "0 14px 42px rgba(15, 23, 42, 0.10)",
        glass: "0 18px 60px rgba(15, 23, 42, 0.18)",
      },
      borderRadius: {
        xl2: "1.25rem",
      },
    },
  },
};
