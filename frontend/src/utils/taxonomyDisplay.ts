import type { LanguageCode } from '../i18n/types';

export interface BilingualLabel {
  name_en: string;
  name_ta?: string | null;
}

/**
 * Use verified backend Tamil label (`name_ta`) when Tamil is active,
 * falling back cleanly to `name_en` when unavailable.
 */
export function getLocalizedTaxonomyName(
  item: BilingualLabel,
  language: LanguageCode
): string {
  if (language === 'ta' && item.name_ta && item.name_ta.trim().length > 0) {
    return item.name_ta;
  }
  return item.name_en;
}
