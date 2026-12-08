export default [
  {
    files: ["public/**/*.js", "tests/js/**/*.mjs"],
    languageOptions: {
      ecmaVersion: 2024,
      sourceType: "module",
      globals: {
        window: "readonly",
        document: "readonly",
        navigator: "readonly",
        localStorage: "readonly",
        fetch: "readonly",
        AbortController: "readonly",
        setTimeout: "readonly",
        clearTimeout: "readonly",
        requestAnimationFrame: "readonly",
        URL: "readonly",
        URLSearchParams: "readonly",
        SpeechSynthesisUtterance: "readonly",
        speechSynthesis: "readonly",
        FileReader: "readonly",
        Blob: "readonly",
        HTMLElement: "readonly",
        HTMLDialogElement: "readonly",
        HTMLInputElement: "readonly",
        HTMLSelectElement: "readonly",
        HTMLButtonElement: "readonly",
        Event: "readonly",
        CustomEvent: "readonly",
        KeyboardEvent: "readonly",
        console: "readonly",
        performance: "readonly",
        caches: "readonly",
        self: "readonly",
        Response: "readonly",
        Request: "readonly"
      }
    },
    rules: {
      "no-undef": "error",
      "no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
      "no-var": "error",
      "prefer-const": "error",
      "eqeqeq": ["error", "always"],
      "complexity": ["error", 8],
      "max-lines": ["error", { max: 200, skipBlankLines: false, skipComments: false }],
      "max-lines-per-function": ["error", { max: 30, skipBlankLines: false, skipComments: false }],
      "max-params": ["error", 6],
      "no-restricted-properties": [
        "error",
        { property: "innerHTML", message: "Use textContent and DOM APIs only." },
        { property: "outerHTML", message: "Use textContent and DOM APIs only." },
        { property: "insertAdjacentHTML", message: "Use textContent and DOM APIs only." }
      ]
    }
  }
];
