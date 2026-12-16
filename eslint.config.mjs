import plugin from '@typescript-eslint/eslint-plugin';
import parser from '@typescript-eslint/parser';

export default [
  {
    files: ['publication/src/**/*.ts', 'scripts/**/*.mjs', 'site/static/*.js'],
    rules: {
      camelcase: [
        'error',
        {
          properties: 'never',
          allow: ['^release_key$', '^digest_content_digest$', '^max_repairs$'],
        },
      ],
      complexity: ['error', 26],
      'no-unused-vars': 'error',
      'no-restricted-imports': [
        'error',
        { patterns: ['**/test/**', '**/tests/**', '**/node_modules/**'] },
      ],
    },
  },
  {
    files: ['publication/src/**/*.ts'],
    languageOptions: { parser },
    plugins: { '@typescript-eslint': plugin },
    rules: {
      // The shared publication engine has two large dispatch functions.
      complexity: ['error', 42],
      'no-unused-vars': 'off',
      '@typescript-eslint/no-unused-vars': 'error',
    },
  },
];
