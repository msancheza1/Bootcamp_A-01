const env = import.meta.env
const phone = (env.VITE_WHATSAPP_NUMBER ?? '').trim()

export const publicConfig = {
  whatsapp: /^\+?[1-9][0-9]{7,14}$/.test(phone) ? phone.replace(/^\+/, '') : '',
  privacy: {
    legalName: (env.VITE_PRIVACY_LEGAL_NAME ?? '').trim(),
    taxId: (env.VITE_PRIVACY_TAX_ID ?? '').trim(),
    address: (env.VITE_PRIVACY_ADDRESS ?? '').trim(),
    email: (env.VITE_PRIVACY_EMAIL ?? '').trim(),
    phone: (env.VITE_PRIVACY_PHONE ?? '').trim(),
    approvedVersion: (env.VITE_PRIVACY_VERSION ?? '').trim(),
    approvedDate: (env.VITE_PRIVACY_DATE ?? '').trim(),
  },
}

export const lawUrl = 'https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=49981'

export function whatsappUrl(message: string) {
  return publicConfig.whatsapp ? `https://wa.me/${publicConfig.whatsapp}?text=${encodeURIComponent(message)}` : null
}
