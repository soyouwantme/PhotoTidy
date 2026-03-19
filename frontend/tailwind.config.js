/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        background: '#F9F8F4',
        foreground: '#2D3A31',
        primary: '#8C9A84',
        secondary: '#DCCFC2',
        border: '#E6E2DA',
        interactive: '#C27B66',
        'soft-clay': '#F2F0EB',
      },
      fontFamily: {
        display: ['"Playfair Display"', 'serif'],
        sans: ['"Source Sans 3"', 'sans-serif'],
      },
      borderRadius: {
        '3xl': '24px',
        'arch': '40px',
      },
      boxShadow: {
        soft: '0 4px 6px -1px rgba(45, 58, 49, 0.05)',
        'soft-md': '0 10px 15px -3px rgba(45, 58, 49, 0.05)',
        'soft-lg': '0 20px 40px -10px rgba(45, 58, 49, 0.05)',
        'soft-xl': '0 25px 50px -12px rgba(45, 58, 49, 0.15)',
      },
      transitionDuration: {
        500: '500ms',
        700: '700ms',
      },
    },
  },
  plugins: [],
}
