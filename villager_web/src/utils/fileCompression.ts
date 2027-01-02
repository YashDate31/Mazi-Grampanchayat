export const MAX_ATTACHMENT_BYTES = 2.5 * 1024 * 1024; // 2.5 MB limit for fast sync

function readRawDataUrl(file: File): Promise<string> {
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => resolve(typeof reader.result === 'string' ? reader.result : '');
    reader.onerror = () => resolve('');
    reader.readAsDataURL(file);
  });
}

function downscaleImage(file: File, maxSide = 1000, quality = 0.72): Promise<string> {
  return new Promise((resolve) => {
    if (typeof Image === 'undefined' || typeof URL === 'undefined' || typeof URL.createObjectURL !== 'function') {
      void readRawDataUrl(file).then(resolve);
      return;
    }
    const objUrl = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      try {
        let { width, height } = img;
        if (width > maxSide || height > maxSide) {
          const ratio = Math.min(maxSide / width, maxSide / height);
          width = Math.max(1, Math.round(width * ratio));
          height = Math.max(1, Math.round(height * ratio));
        }
        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        if (!ctx) {
          URL.revokeObjectURL(objUrl);
          void readRawDataUrl(file).then(resolve);
          return;
        }
        ctx.fillStyle = '#FFFFFF';
        ctx.fillRect(0, 0, width, height);
        ctx.drawImage(img, 0, 0, width, height);
        URL.revokeObjectURL(objUrl);
        resolve(canvas.toDataURL('image/jpeg', quality));
      } catch {
        URL.revokeObjectURL(objUrl);
        void readRawDataUrl(file).then(resolve);
      }
    };
    img.onerror = () => {
      URL.revokeObjectURL(objUrl);
      void readRawDataUrl(file).then(resolve);
    };
    img.src = objUrl;
  });
}

/**
 * Reads an image or document attachment while keeping payloads compact enough for Supabase Free Tier sync.
 */
export async function readAndCompressAttachment(
  file: File,
  lang: 'mr' | 'en' = 'en'
): Promise<{ dataUrl: string; error?: string }> {
  const isImage = file.type.startsWith('image/') && file.type !== 'image/svg+xml';
  if (isImage) {
    const dataUrl = await downscaleImage(file, 1000, 0.72);
    return { dataUrl };
  }
  if (file.size > MAX_ATTACHMENT_BYTES) {
    return {
      dataUrl: '',
      error:
        lang === 'mr'
          ? `फाइल "${file.name}" खूप मोठी आहे (कमाल 2.5 MB मर्यादा).`
          : `File "${file.name}" exceeds the 2.5 MB upload limit for cloud sync.`,
    };
  }
  return { dataUrl: await readRawDataUrl(file) };
}
