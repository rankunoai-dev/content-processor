/** Which links are the app's downloads, and the file name a download is saved under. */

const FILE_LIKE = /(\.(zip|xlsx|csv|docx|pdf|json|md|txt)$)|\/workbook$|\/zip$|\/exports\//i;

/** Whether a link is one of the app's downloads. */
export function isAppDownload(anchor: HTMLAnchorElement, origin = window.location.origin): boolean {
  if (!anchor.href || anchor.target === '_blank') return false;
  let url: URL;
  try {
    url = new URL(anchor.href, origin);
  } catch {
    return false;
  }
  if (url.origin !== origin || !url.pathname.startsWith('/api/')) return false;
  return anchor.hasAttribute('download') || FILE_LIKE.test(url.pathname);
}

/** The file name from Content-Disposition (RFC 5987 first), else a fallback. */
export function fileNameOf(disposition: string | null, fallback: string): string {
  if (disposition) {
    const star = /filename\*\s*=\s*([^']*)''([^;]+)/i.exec(disposition);
    if (star?.[2]) {
      try {
        return decodeURIComponent(star[2].trim().replace(/^"|"$/g, ''));
      } catch {
        /* fall through */
      }
    }
    const plain = /filename\s*=\s*"?([^";]+)"?/i.exec(disposition);
    if (plain?.[1]) return plain[1].trim();
  }
  return fallback;
}
