import React, { useEffect, useRef, useState } from 'react'

function GarmentIcon({ className = '' }) {
  return (
    <svg viewBox="0 0 48 48" aria-hidden="true" className={className}>
      <path d="M14 10 20 7Q24 13 28 7L34 10 42 19 35 25 32 21V41H16V21L13 25 6 19Z" />
    </svg>
  )
}

function UploadIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="ci-upload-svg">
      <path d="M12 15V4m0 0-4 4m4-4 4 4" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function FullscreenIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function DownloadIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 4v11m0 0-4-4m4 4 4-4" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function CopyIcon({ copied }) {
  if (copied) {
    return (
      <svg viewBox="0 0 24 24" aria-hidden="true" className="ci-copy-icon is-copied">
        <path d="M5 13l4 4L19 7" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  }
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="ci-copy-icon">
      <rect x="9" y="9" width="11" height="11" rx="2" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" strokeLinecap="round" />
    </svg>
  )
}

function cropUrl(ticket, box) {
  if (!ticket || !box) return null
  return `/api/session/${ticket}/crop?box=${box.map((v) => Math.round(v)).join(',')}`
}

export default function App() {
  const [config, setConfig] = useState({ ui_preview: false, examples: [] })
  const [stage, setStage] = useState('upload') // upload | busy | confirm | manual | result
  const [busyText, setBusyText] = useState('')
  const [error, setError] = useState('')
  const [dragActive, setDragActive] = useState(false)

  const [session, setSession] = useState(null) // { ticket, width, height, source_url, candidates }
  const [candidateIndex, setCandidateIndex] = useState(0)
  const [points, setPoints] = useState([])
  const [manualBox, setManualBox] = useState(null)
  const [manualNote, setManualNote] = useState('Önce bir köşeye, ardından karşı köşeye tıklayın.')

  const [result, setResult] = useState(null)
  const [hoveredRank, setHoveredRank] = useState(null)
  const [copiedHex, setCopiedHex] = useState('')
  const [copyMessage, setCopyMessage] = useState('')
  const [copiedSummary, setCopiedSummary] = useState(false)
  const [busyElapsed, setBusyElapsed] = useState(0)
  const [lightboxUrl, setLightboxUrl] = useState(null)

  const fileInputRef = useRef(null)
  const manualImgRef = useRef(null)
  const activeRunRef = useRef(0)
  const abortRef = useRef(null)
  const ticketRef = useRef(null)

  useEffect(() => {
    fetch('/api/config')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data) setConfig(data)
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (stage !== 'busy') {
      setBusyElapsed(0)
      return
    }
    const started = performance.now()
    const timer = window.setInterval(() => {
      setBusyElapsed((performance.now() - started) / 1000)
    }, 200)
    return () => window.clearInterval(timer)
  }, [stage])

  useEffect(() => {
    const onPaste = (event) => {
      if (stage !== 'upload' && stage !== 'result') return
      const items = event.clipboardData?.items
      if (!items) return
      for (const item of items) {
        if (item.type && item.type.startsWith('image/')) {
          const file = item.getAsFile()
          if (file) {
            event.preventDefault()
            handleFileSelected(file)
            return
          }
        }
      }
    }
    window.addEventListener('paste', onPaste)
    return () => window.removeEventListener('paste', onPaste)
  }, [stage])

  useEffect(() => {
    const onKeyDown = (event) => {
      if (event.key === 'Escape' && lightboxUrl) {
        setLightboxUrl(null)
        return
      }
      if (lightboxUrl) return
      if (stage === 'confirm' && session?.candidates?.[candidateIndex]) {
        if (event.key === 'Enter') {
          event.preventDefault()
          runAnalysis(session.candidates[candidateIndex].box, 'confirm')
        }
      } else if (stage === 'manual' && manualBox && event.key === 'Enter') {
        event.preventDefault()
        runAnalysis(manualBox, 'manual')
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [lightboxUrl, stage, session, candidateIndex, manualBox])

  function cancelServerTicket(ticket) {
    if (!ticket) return
    fetch(`/api/session/${ticket}/cancel`, { method: 'POST', keepalive: true }).catch(() => {})
  }

  function resetFlow() {
    activeRunRef.current += 1
    if (abortRef.current) {
      abortRef.current.abort()
      abortRef.current = null
    }
    if (ticketRef.current) {
      cancelServerTicket(ticketRef.current)
      ticketRef.current = null
    }
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
    setStage('upload')
    setBusyText('')
    setError('')
    setSession(null)
    setCandidateIndex(0)
    setPoints([])
    setManualBox(null)
    setManualNote('Önce bir köşeye, ardından karşı köşeye tıklayın.')
    setResult(null)
    setHoveredRank(null)
    setCopiedHex('')
    setCopyMessage('')
    setLightboxUrl(null)
  }

  function openManualView(nextSession = session, keepError = '') {
    setSession(nextSession)
    setPoints([])
    setManualBox(null)
    setManualNote('Önce bir köşeye, ardından karşı köşeye tıklayın.')
    setError(keepError)
    setStage('manual')
  }

  async function startDetection(formData, exampleId = null) {
    const prevTicket = ticketRef.current
    activeRunRef.current += 1
    const runId = activeRunRef.current
    if (abortRef.current) {
      abortRef.current.abort()
    }
    if (prevTicket) {
      cancelServerTicket(prevTicket)
      ticketRef.current = null
    }

    const controller = new AbortController()
    abortRef.current = controller

    setError('')
    setResult(null)
    setCopiedHex('')
    setCopyMessage('')
    setHoveredRank(null)
    setBusyText('Kıyafet algılanıyor')
    setStage('busy')

    try {
      const url = exampleId !== null ? `/api/detect?example_id=${exampleId}` : '/api/detect'
      const res = await fetch(url, {
        method: 'POST',
        body: exampleId !== null ? undefined : formData,
        signal: controller.signal,
      })
      const data = await res.json().catch(() => ({}))
      if (runId !== activeRunRef.current) return
      if (!res.ok) {
        setStage('upload')
        setBusyText('')
        setError(data.detail || 'Fotoğraf işlenemedi. JPG, PNG veya WEBP biçiminde başka bir fotoğraf deneyin.')
        return
      }
      if (data.cancelled) return

      ticketRef.current = data.ticket
      setSession(data)
      setCandidateIndex(0)
      setBusyText('')
      if (data.candidates && data.candidates.length > 0) {
        setError(data.warning || '')
        setStage('confirm')
      } else {
        openManualView(data, data.warning || '')
      }
    } catch (err) {
      if (err?.name === 'AbortError' || runId !== activeRunRef.current) return
      setStage('upload')
      setBusyText('')
      setError('Fotoğraf işlenemedi. JPG, PNG veya WEBP biçiminde başka bir fotoğraf deneyin.')
    }
  }

  function handleFileSelected(file) {
    if (!file) return
    const formData = new FormData()
    formData.append('file', file)
    startDetection(formData)
  }

  function handleInputChange(event) {
    const file = event.target.files?.[0]
    if (file) {
      handleFileSelected(file)
    }
    event.target.value = ''
  }

  function handleDrop(event) {
    event.preventDefault()
    setDragActive(false)
    const file = event.dataTransfer?.files?.[0]
    if (file) {
      handleFileSelected(file)
    }
  }

  function handleRejectCandidate() {
    if (!session) return
    const nextIdx = candidateIndex + 1
    if (nextIdx < session.candidates.length) {
      setCandidateIndex(nextIdx)
      setError('')
    } else {
      openManualView(session, '')
    }
  }

  function handleManualClick(event) {
    if (!session || !manualImgRef.current) return
    const rect = manualImgRef.current.getBoundingClientRect()
    if (!rect.width || !rect.height) return

    const x = Math.max(0, Math.min(session.width, ((event.clientX - rect.left) / rect.width) * session.width))
    const y = Math.max(0, Math.min(session.height, ((event.clientY - rect.top) / rect.height) * session.height))
    const nextPoints = points.length >= 2 ? [[x, y]] : [...points, [x, y]]

    if (nextPoints.length === 1) {
      setPoints(nextPoints)
      setManualBox(null)
      setManualNote('Şimdi karşı köşeye tıklayın.')
      setError('')
      return
    }

    const [p1, p2] = nextPoints
    const box = [
      Math.floor(Math.min(p1[0], p2[0])),
      Math.floor(Math.min(p1[1], p2[1])),
      Math.ceil(Math.max(p1[0], p2[0])),
      Math.ceil(Math.max(p1[1], p2[1])),
    ]
    if (box[2] - box[0] < 8 || box[3] - box[1] < 8) {
      setPoints([])
      setManualBox(null)
      setManualNote('Kutu çok küçük; kıyafetin tamamını seçin.')
      return
    }
    setPoints(nextPoints)
    setManualBox(box)
    setManualNote('Seçilen alan hazır.')
    setError('')
  }

  async function runAnalysis(box, previousStage) {
    if (!session || !box) return
    if (config.ui_preview) {
      setError('Önizleme modunda model çalışmaz. Gerçek analiz için modelle başlatın.')
      return
    }

    const runId = activeRunRef.current
    if (abortRef.current) {
      abortRef.current.abort()
    }
    const controller = new AbortController()
    abortRef.current = controller

    setError('')
    setBusyText('Kıyafet analiz ediliyor')
    setStage('busy')

    try {
      const res = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ticket: session.ticket, box }),
        signal: controller.signal,
      })
      const data = await res.json().catch(() => ({}))
      if (runId !== activeRunRef.current) return
      if (!res.ok) {
        setBusyText('')
        setStage(previousStage)
        setError(data.detail || 'Analiz tamamlanamadı. Yeniden deneyin veya kıyafeti elle seçin.')
        return
      }
      if (data.cancelled) return

      setBusyText('')
      setResult(data)
      setCopiedHex('')
      setCopyMessage('')
      setHoveredRank(null)
      setStage('result')
    } catch (err) {
      if (err?.name === 'AbortError' || runId !== activeRunRef.current) return
      setBusyText('')
      setStage(previousStage)
      setError('Analiz tamamlanamadı. Yeniden deneyin veya kıyafeti elle seçin.')
    }
  }

  async function handleCopyHex(hexCode) {
    try {
      await navigator.clipboard.writeText(hexCode)
      setCopiedHex(hexCode)
      setCopyMessage(`${hexCode} kopyalandı`)
      window.setTimeout(() => {
        setCopiedHex((prev) => (prev === hexCode ? '' : prev))
      }, 1800)
    } catch {
      setCopyMessage('HEX kodunu seçip kopyalayabilirsiniz.')
    }
  }

  const currentCandidate = session?.candidates?.[candidateIndex] || null
  const isLastCandidate = session ? candidateIndex + 1 >= session.candidates.length : true
  const manualPreviewUrl = session && manualBox ? cropUrl(session.ticket, manualBox) : null

  return (
    <div className="ci-shell">
      <header className="ci-header">
        <div className="ci-brand">
          <div className="ci-brand-mark">
            <GarmentIcon />
          </div>
          <h1>Kıyafet analizi</h1>
        </div>
        {stage !== 'upload' && (
          <button type="button" className="ci-btn ci-btn-ghost" onClick={resetFlow}>
            Kapat ×
          </button>
        )}
      </header>

      {config.ui_preview && (
        <p className="ci-preview-warning">Arayüz önizlemesi. Model tahmini üretilmez.</p>
      )}

      {error && (
        <div className="ci-error" role="alert">
          {error}
        </div>
      )}

      <main className="ci-main">
        {stage === 'upload' && (
          <section className="ci-stage ci-upload-stage">
            <div
              className={`ci-dropzone ${dragActive ? 'is-drag-active' : ''}`}
              role="button"
              tabIndex={0}
              aria-label="Kıyafet fotoğrafı yükleme alanı"
              onClick={() => fileInputRef.current?.click()}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  fileInputRef.current?.click()
                }
              }}
              onDragOver={(e) => {
                e.preventDefault()
                setDragActive(true)
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".jpg,.jpeg,.png,.webp,.bmp,image/jpeg,image/png,image/webp,image/bmp"
                className="ci-sr-only"
                onChange={handleInputChange}
              />
              <div className="ci-upload-icon-wrap">
                <UploadIcon />
              </div>
              <span className="ci-upload-title">Fotoğraf ekle</span>
              <span className="ci-upload-hint">Sürükleyip bırakın, seçin veya yapıştırın (Ctrl/Cmd+V · JPG, PNG, WEBP)</span>
            </div>

            {config.examples?.length > 0 && (
              <div className="ci-examples">
                <span>Örnek fotoğraflar</span>
                <div className="ci-example-list">
                  {config.examples.map((ex) => (
                    <button
                      key={ex.id}
                      type="button"
                      className="ci-example-chip"
                      onClick={() => startDetection(null, ex.id)}
                    >
                      <img src={`/api/examples/${ex.id}`} alt={ex.name} />
                      <span>{ex.name}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </section>
        )}

        {stage === 'busy' && (
          <section className="ci-stage ci-busy-stage" role="status" aria-live="polite">
            <div className="ci-scan-frame">
              <GarmentIcon className="ci-scan-garment" />
              <span className="ci-scan-line" />
            </div>
            <h2>{busyText}</h2>
            {busyElapsed >= 0.4 && (
              <p className="ci-upload-hint" style={{ marginTop: '-4px' }}>{busyElapsed.toFixed(1)} sn</p>
            )}
            <span className="ci-loading-dots" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
          </section>
        )}

        {stage === 'confirm' && currentCandidate && (
          <section className="ci-stage ci-confirm-stage">
            <div className="ci-heading-center">
              <h2>Seçtiğiniz kıyafet bu mu?</h2>
              {candidateIndex > 0 && <p>Diğer bulunan kıyafet</p>}
            </div>

            <div className="ci-media-card ci-candidate-card">
              <img
                src={currentCandidate.crop_url}
                alt="Önerilen kıyafet kırpımı"
                className="ci-candidate-img"
              />
              <div className="ci-media-tools">
                <button
                  type="button"
                  className="ci-icon-btn"
                  title="Tam ekran"
                  aria-label="Tam ekran görüntüle"
                  onClick={() => setLightboxUrl(currentCandidate.crop_url)}
                >
                  <FullscreenIcon />
                </button>
              </div>
            </div>

            <div className="ci-action-row ci-confirm-actions">
              <button type="button" className="ci-btn ci-btn-secondary" onClick={handleRejectCandidate}>
                {isLastCandidate ? 'Hayır, elle seçeceğim' : 'Hayır, diğer kıyafet'}
              </button>
              <button
                type="button"
                className="ci-btn ci-btn-primary"
                onClick={() => runAnalysis(currentCandidate.box, 'confirm')}
              >
                Evet, analiz et
              </button>
            </div>
          </section>
        )}

        {stage === 'manual' && session && (
          <section className="ci-stage ci-manual-stage">
            <div className="ci-heading-center">
              <h2>Kıyafeti siz seçin.</h2>
              <p>Kıyafetin iki karşı köşesine tıklayın.</p>
            </div>

            <div className="ci-manual-grid">
              <div className="ci-media-card ci-manual-source-card">
                <div className="ci-manual-canvas" onClick={handleManualClick}>
                  <img
                    ref={manualImgRef}
                    src={session.source_url}
                    alt="Elle seçim için fotoğraf"
                    draggable={false}
                  />
                  {points.length === 1 && (
                    <span
                      className="ci-corner-pin"
                      style={{
                        left: `${(points[0][0] / session.width) * 100}%`,
                        top: `${(points[0][1] / session.height) * 100}%`,
                      }}
                    />
                  )}
                  {manualBox && (
                    <div
                      className="ci-selection-rect"
                      style={{
                        left: `${(manualBox[0] / session.width) * 100}%`,
                        top: `${(manualBox[1] / session.height) * 100}%`,
                        width: `${((manualBox[2] - manualBox[0]) / session.width) * 100}%`,
                        height: `${((manualBox[3] - manualBox[1]) / session.height) * 100}%`,
                      }}
                    />
                  )}
                </div>
              </div>

              <div className="ci-media-card ci-manual-preview-card">
                <span className="ci-card-kicker">Seçilen alan</span>
                {manualPreviewUrl ? (
                  <>
                    <img src={manualPreviewUrl} alt="Seçilen alan önizlemesi" className="ci-manual-preview-img" />
                    <div className="ci-media-tools">
                      <button
                        type="button"
                        className="ci-icon-btn"
                        title="Tam ekran"
                        aria-label="Tam ekran görüntüle"
                        onClick={() => setLightboxUrl(manualPreviewUrl)}
                      >
                        <FullscreenIcon />
                      </button>
                    </div>
                  </>
                ) : (
                  <div className="ci-preview-placeholder">
                    <span>İki köşe seçildiğinde kırpım burada görünür</span>
                  </div>
                )}
              </div>
            </div>

            <p className="ci-selection-help">{manualNote}</p>

            <div className="ci-action-row ci-manual-actions">
              <button
                type="button"
                className="ci-btn ci-btn-secondary"
                onClick={() => openManualView(session, '')}
              >
                Seçimi sıfırla
              </button>
              <button
                type="button"
                className="ci-btn ci-btn-primary"
                disabled={!manualBox}
                onClick={() => runAnalysis(manualBox, 'manual')}
              >
                Seçilen kıyafeti analiz et
              </button>
            </div>
          </section>
        )}

        {stage === 'result' && result && (
          <section className="ci-stage ci-result-stage">
            <div className="ci-result-left">
              <div className="ci-garment-heading">
                <h2>{result.garment_type_tr}</h2>
              </div>

              <div className="ci-media-card ci-result-photo-card">
                <img
                  src={result.crop_url}
                  alt={result.garment_type_tr}
                  className="ci-result-photo"
                />
                <div className="ci-media-tools">
                  <button
                    type="button"
                    className="ci-icon-btn"
                    title="Tam ekran"
                    aria-label="Tam ekran görüntüle"
                    onClick={() => setLightboxUrl(result.crop_url)}
                  >
                    <FullscreenIcon />
                  </button>
                  <a
                    href={result.crop_url}
                    download="kiyafet-kirpim.png"
                    className="ci-icon-btn"
                    title="İndir"
                    aria-label="Kırpımı indir"
                  >
                    <DownloadIcon />
                  </a>
                </div>
              </div>

              <div className="ci-action-row ci-result-actions">
                <button
                  type="button"
                  className="ci-btn ci-btn-secondary"
                  onClick={() => openManualView(session, '')}
                >
                  Seçimi değiştir
                </button>
                <button type="button" className="ci-btn ci-btn-primary" onClick={resetFlow}>
                  Yeni fotoğraf
                </button>
              </div>
            </div>

            <div className="ci-result-right">
              {result.colors?.length > 0 && (
                <section className="ci-panel ci-palette-section">
                  <h3>Renk paleti</h3>
                  <div className="ci-palette-layout">
                    <div className="ci-palette-wheel" aria-label="Ton ve doygunluk paleti">
                      {result.colors.map((item) => (
                        <span
                          key={item.rank}
                          className={`ci-palette-dot ${hoveredRank === item.rank ? 'is-active' : ''}`}
                          style={{
                            left: `${item.x_pct}%`,
                            top: `${item.y_pct}%`,
                            '--swatch': item.hex,
                          }}
                          title={`Renk ${item.rank}: ${item.name} ${item.hex}`}
                          onMouseEnter={() => setHoveredRank(item.rank)}
                          onMouseLeave={() => setHoveredRank(null)}
                        >
                          {item.rank}
                        </span>
                      ))}
                    </div>

                    <div className="ci-palette-legend">
                      {result.colors.map((item) => (
                        <button
                          key={item.rank}
                          type="button"
                          className={`ci-color-card ${hoveredRank === item.rank ? 'is-active' : ''}`}
                          aria-label={`Renk ${item.rank}, ${item.name}, ${item.hex}. HEX kodunu kopyala`}
                          onClick={() => handleCopyHex(item.hex)}
                          onMouseEnter={() => setHoveredRank(item.rank)}
                          onMouseLeave={() => setHoveredRank(null)}
                        >
                          <span className="ci-color-chip" style={{ backgroundColor: item.hex }} />
                          <span className="ci-color-text">
                            <small>Renk {item.rank}</small>
                            <strong>{item.name}</strong>
                            <span className="ci-hex-code">{item.hex}</span>
                          </span>
                          <CopyIcon copied={copiedHex === item.hex} />
                        </button>
                      ))}
                    </div>
                  </div>
                  <span className="ci-copy-feedback" role="status" aria-live="polite">
                    {copyMessage}
                  </span>
                </section>
              )}

              {result.attributes?.length > 0 && (
                <section className="ci-panel ci-attribute-section">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
                    <h3>Özellikler</h3>
                    <button
                      type="button"
                      className="ci-btn ci-btn-secondary"
                      style={{ padding: '4px 10px', fontSize: '12px' }}
                      onClick={() => {
                        const lines = [
                          `Tür: ${result.garment_type_tr}`,
                          ...(result.colors || []).map((c) => `Renk ${c.rank}: ${c.name} (${c.hex})`),
                          ...(result.attributes || []).map((a) => `${a.title_tr}: ${a.value_tr}`),
                        ]
                        navigator.clipboard?.writeText(lines.join('\n')).then(() => {
                          setCopiedSummary(true)
                          window.setTimeout(() => setCopiedSummary(false), 1800)
                        }).catch(() => {})
                      }}
                    >
                      {copiedSummary ? 'Kopyalandı ✓' : 'Özeti kopyala'}
                    </button>
                  </div>
                  <dl className="ci-attribute-list">
                    {result.attributes.map((attr) => (
                      <div key={attr.feature} className="ci-attribute-row">
                        <dt>{attr.title_tr}</dt>
                        <dd>{attr.value_tr}</dd>
                      </div>
                    ))}
                  </dl>
                </section>
              )}
            </div>
          </section>
        )}
      </main>

      {lightboxUrl && (
        <div
          className="ci-lightbox"
          role="dialog"
          aria-modal="true"
          aria-label="Tam ekran görsel"
          onClick={() => setLightboxUrl(null)}
        >
          <button
            type="button"
            className="ci-lightbox-close"
            aria-label="Kapat"
            onClick={() => setLightboxUrl(null)}
          >
            ×
          </button>
          <img
            src={lightboxUrl}
            alt="Tam ekran kıyafet görseli"
            onClick={(e) => e.stopPropagation()}
          />
        </div>
      )}
    </div>
  )
}
