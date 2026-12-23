import localFont from "next/font/local";

// One family in two files: the browser takes the file whose range holds the letter
const cyrillic = localFont({
  src: "./jost-cyrillic-wght-normal.woff2",
  weight: "100 900",
  display: "swap",
  variable: "--font-cyrillic",
  adjustFontFallback: false,
  declarations: [{ prop: "unicode-range", value: "U+0301, U+0400-045F, U+0490-0491, U+04B0-04B1, U+2116" }],
});

const latin = localFont({
  src: "./jost-latin-wght-normal.woff2",
  weight: "100 900",
  display: "swap",
  variable: "--font-latin",
  adjustFontFallback: "Arial",
  declarations: [
    {
      prop: "unicode-range",
      value:
        "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD",
    },
  ],
});

export const FONT_CLASSES = `${cyrillic.variable} ${latin.variable}`;
