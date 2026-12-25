import eslint from '@eslint/js';
import angular from 'angular-eslint';
import { defineConfig } from 'eslint/config';
import tseslint from 'typescript-eslint';

const noImport = (names, message) => ({
  'no-restricted-imports': ['error', { paths: names.map((name) => ({ name, message })) }],
});

export default defineConfig(
  { ignores: ['dist/', '.angular/', 'projects/api/src/generated/'] },
  {
    files: ['projects/**/*.ts'],
    extends: [eslint.configs.recommended, tseslint.configs.strict, angular.configs.tsRecommended],
    processor: angular.processInlineTemplates,
    rules: {
      // Angular components are often a decorator on an empty class.
      '@typescript-eslint/no-extraneous-class': ['error', { allowWithDecorator: true }],
      '@angular-eslint/component-selector': [
        'error',
        [
          { type: 'element', prefix: 'hh', style: 'kebab-case' },
          { type: 'attribute', prefix: 'hh', style: 'camelCase' },
        ],
      ],
      '@angular-eslint/directive-selector': [
        'error',
        { type: 'attribute', prefix: 'hh', style: 'camelCase' },
      ],
      '@angular-eslint/prefer-on-push-component-change-detection': 'error',
    },
  },
  {
    files: ['projects/api/**/*.ts'],
    rules: noImport(['ui'], 'The api library does not use the ui library.'),
  },
  {
    files: ['projects/ui/**/*.ts'],
    rules: noImport(
      ['api', '@angular/common/http'],
      'Shared parts receive inputs and send outputs. Pages fetch data.',
    ),
  },
  {
    files: ['projects/**/*.html'],
    extends: [angular.configs.templateRecommended, angular.configs.templateAccessibility],
  },
);
