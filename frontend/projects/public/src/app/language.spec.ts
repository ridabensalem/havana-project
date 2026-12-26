import { addressIn, languageOf } from './language';

describe('the address of a language', () => {
  it('is the first part of the path', () => {
    expect(['/', '/ar', '/ar/', '/fr/shifts/x', '/arrive', '/my-shifts'].map(languageOf)).toEqual([
      'en',
      'ar',
      'ar',
      'fr',
      'en',
      'en',
    ]);
  });

  it('keeps the page, and the key of a volunteer', () => {
    expect(addressIn('ar', '/')).toBe('/ar/');
    expect(addressIn('en', '/ar/')).toBe('/');
    expect(addressIn('fr', '/ar/my-shifts#key')).toBe('/fr/my-shifts#key');
    expect(addressIn('en', '/fr/shifts/serve-dinner?x=1')).toBe('/shifts/serve-dinner?x=1');
  });
});
