import next from "eslint-config-next";
export default [
  ...next,
  {
    files: ["**/*.{js,jsx,ts,tsx}"],
    rules: { "react-hooks/set-state-in-effect": "warn" },
  },
];
