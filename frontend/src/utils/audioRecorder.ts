/**
 * Batch-only browser audio MIME selection and extension helpers for MediaRecorder.
 * Ensures zero reliance on browser SpeechRecognition / live streaming captions.
 */

export const MAX_RECORDING_SECONDS = 180 // 3 minutes default citizen cap
export const MAX_UPLOAD_MB = 25
export const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
export const MIN_AUDIO_BYTES = 256

export function selectSupportedAudioMimeType(): string | undefined {
  if (typeof MediaRecorder === 'undefined' || typeof MediaRecorder.isTypeSupported !== 'function') {
    return undefined
  }
  const candidates = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/ogg;codecs=opus',
    'audio/ogg',
    'audio/mp4',
  ]
  return candidates.find((mime) => {
    try {
      return MediaRecorder.isTypeSupported(mime)
    } catch {
      return false
    }
  })
}

export function extensionForMimeType(mimeType?: string): string {
  const m = (mimeType || '').toLowerCase()
  if (m.includes('ogg')) return 'ogg'
  if (m.includes('mp4') || m.includes('m4a') || m.includes('aac')) return 'm4a'
  if (m.includes('wav')) return 'wav'
  if (m.includes('mpeg') || m.includes('mp3')) return 'mp3'
  return 'webm'
}

export function formatElapsed(seconds: number): string {
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
}

export function releaseMediaStream(stream: MediaStream | null): void {
  if (!stream) return
  try {
    stream.getTracks().forEach((track) => {
      try {
        track.onended = null
        track.stop()
      } catch {
        // ignore stop errors on already-ended tracks
      }
    })
  } catch {
    // noop
  }
}
