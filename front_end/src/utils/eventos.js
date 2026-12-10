export function getLinkComprovacao(evento) {
  const link = (
    evento?.link_comprovacao ||
    evento?.linkComprovacao ||
    evento?.comprovacao ||
    evento?.link ||
    ''
  );

  if (typeof link !== 'string') return '';
  const trimmed = link.trim();
  try {
    const url = new URL(trimmed);
    if (!['http:', 'https:'].includes(url.protocol) || !url.hostname) return '';
    return trimmed;
  } catch {
    return '';
  }
}
