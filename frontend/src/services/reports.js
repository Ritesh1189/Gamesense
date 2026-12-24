import api from './api'

/** When the server answers a blob request with an error, the JSON message arrives as a Blob: read it out. */
export async function blobErrorMessage(err) {
  const data = err?.response?.data
  if (data instanceof Blob) {
    try {
      const j = JSON.parse(await data.text())
      return j.error || 'Something went wrong. Please try again.'
    } catch { /* fall through */ }
  }
  return err?.response?.data?.error || 'Cannot reach the server. Please try again.'
}

/** Download a report PDF. The login token must travel in a header, so a plain <a href> cannot be used. */
export async function downloadReport(reportId) {
  const res = await api.get(`/reports/${encodeURIComponent(reportId)}/download`, { responseType: 'blob' })
  const url = URL.createObjectURL(res.data)
  const a = document.createElement('a')
  a.href = url
  a.download = `GameSense-Report-${reportId}.pdf`
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 5000)
}

export const formatWhen = (iso) =>
  new Date(iso).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
