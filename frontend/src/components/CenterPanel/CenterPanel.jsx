import React, { useState } from 'react'
import Canvas2D from '../Canvas2D/Canvas2D'
import Canvas3D from '../Canvas3D/Canvas3D'

const Icons = {
    Download: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" /></svg>,
    Blueprint: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 9h18" /><path d="M9 21V9" /></svg>,
    Document: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z" /><polyline points="14 2 14 8 20 8" /></svg>,
    Image: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="3" width="18" height="18" rx="2" /><circle cx="8.5" cy="8.5" r="1.5" /><polyline points="21 15 16 10 5 21" /></svg>,
    Code: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="16 18 22 12 16 6" /><polyline points="8 6 2 12 8 18" /></svg>,
    Plus: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="12" y1="5" x2="12" y2="19" /><line x1="5" y1="12" x2="19" y2="12" /></svg>,
    Minus: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="5" y1="12" x2="19" y2="12" /></svg>,
    Reset: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 12" /></svg>,
    ChevronDown: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="6 9 12 15 18 9" /></svg>
}

export default function CenterPanel({ data, is3D }) {
    const [visualAction, setVisualAction] = useState(null)
    const [showExport, setShowExport] = useState(false)
    const exportRef = React.useRef(null)

    const handleAction = (type) => {
        setVisualAction({ type, timestamp: Date.now() })
    }

    // Close dropdown on click outside or Escape
    React.useEffect(() => {
        const handleClickOutside = (event) => {
            if (exportRef.current && !exportRef.current.contains(event.target)) {
                setShowExport(false)
            }
        }
        const handleEsc = (event) => {
            if (event.key === 'Escape') setShowExport(false)
        }
        document.addEventListener('mousedown', handleClickOutside)
        document.addEventListener('keydown', handleEsc)
        return () => {
            document.removeEventListener('mousedown', handleClickOutside)
            document.removeEventListener('keydown', handleEsc)
        }
    }, [])

    const handleExport = (format) => {
        if (!data || !data.svg) return
        const filename = `blueprint_${new Date().toISOString().slice(0, 10)}`

        if (format === 'json') {
            const blob = new Blob([JSON.stringify(data.geometry, null, 2)], { type: 'application/json' })
            const url = URL.createObjectURL(blob)
            const a = document.createElement('a')
            a.href = url
            a.download = `${filename}.json`
            a.click()
            URL.revokeObjectURL(url)
        } else if (format === 'svg') {
            const blob = new Blob([data.svg], { type: 'image/svg+xml' })
            const url = URL.createObjectURL(blob)
            const a = document.createElement('a')
            a.href = url
            a.download = `${filename}.svg`
            a.click()
            URL.revokeObjectURL(url)
        } else if (format === 'png') {
            const parser = new DOMParser()
            const doc = parser.parseFromString(data.svg, 'image/svg+xml')
            const svgEl = doc.documentElement
            const viewBox = svgEl.getAttribute('viewBox').split(' ').map(parseFloat)
            const width = viewBox[2] || 800
            const height = viewBox[3] || 600

            const canvas = document.createElement('canvas')
            const scale = 2 // Higher resolution
            canvas.width = width * scale
            canvas.height = height * scale
            const ctx = canvas.getContext('2d')

            // White background
            ctx.fillStyle = 'white'
            ctx.fillRect(0, 0, canvas.width, canvas.height)

            const img = new Image()
            const svgBlob = new Blob([data.svg], { type: 'image/svg+xml;charset=utf-8' })
            const url = URL.createObjectURL(svgBlob)

            img.onload = () => {
                ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
                const pngUrl = canvas.toDataURL('image/png')
                const a = document.createElement('a')
                a.href = pngUrl
                a.download = `${filename}.png`
                a.click()
                URL.revokeObjectURL(url)
            }
            img.src = url
        } else if (format === 'pdf') {
            const printWindow = window.open('', '_blank')
            if (printWindow) {
                printWindow.document.write(`
                    <html>
                        <head><title>${filename}</title></head>
                        <body style="margin:0; display:flex; justify-content:center; align-items:center;">
                            ${data.svg}
                            <script>
                                setTimeout(() => {
                                    window.print();
                                    window.close();
                                }, 500);
                            </script>
                        </body>
                    </html>
                `)
                printWindow.document.close()
            }
        }
        setShowExport(false)
    }

    if (!data || !data.geometry) {
        return (
            <div className="flex justify-center items-center h-full flex-col text-secondary">
                <div style={{ fontSize: 24, marginBottom: 8, color: '#CBD5E1' }}>▨</div>
                <div>No blueprint generated</div>
            </div>
        )
    }

    // Styles
    const btnStyle = {
        height: '36px',
        padding: '0 14px',
        borderRadius: '8px',
        background: '#FFFFFF',
        border: '1px solid #E2E8F0',
        color: '#0F172A',
        fontSize: '13px',
        fontWeight: '500',
        cursor: 'pointer',
        display: 'flex',
        alignItems: 'center',
        gap: '8px',
        transition: 'all 0.1s ease',
        outline: 'none'
    }

    // Helper for hover effects would be nice, butinline styles are tricky with hover.
    // We'll trust the class names or standard CSS for hover if possible, 
    // or use a simple wrapper/state if strict adherence to "no external css file" is needed.
    // However, the user provided specs for "Hover". 
    // I'll add a simple style tag or use Tailwind util classes that match roughly, 
    // OR simply use inline style based on state? No, that's too heavy.
    // I will use tailwind classes that map to these values where possible, and inline for specific overrides.
    // User requested "Hover: Background: #F8FAFC". Tailwind `hover:bg-slate-50`.

    const PRO_BTN_CLASS = "flex items-center gap-2 h-[36px] px-[14px] rounded-lg bg-white border border-slate-200 text-slate-900 text-[13px] font-medium hover:bg-slate-50 active:bg-slate-100 transition-colors focus:ring-2 focus:ring-slate-100 outline-none select-none"
    const ICON_CLASS = "text-slate-500"

    return (
        <div style={{ width: '100%', height: '100%', background: '#F1F5F9', position: 'relative' }}>
            {is3D ? (
                <Canvas3D geometry={data.geometry} action={visualAction} />
            ) : (
                <Canvas2D svgString={data.svg} action={visualAction} />
            )}

            {/* Toolbar Container - Absolute Positioned */}
            <div style={{
                position: 'absolute', bottom: 24, right: 24,
                display: 'flex', gap: '12px', alignItems: 'flex-end',
                pointerEvents: 'none'
            }}>

                {/* Export Group */}
                <div style={{ position: 'relative', pointerEvents: 'auto' }} ref={exportRef}>
                    {showExport && (
                        <div className="dropdown" style={{ position: 'absolute', bottom: '100%', right: 0, marginBottom: '8px' }}>
                            {[
                                { id: 'svg', label: 'SVG Blueprint', icon: <Icons.Blueprint /> },
                                { id: 'pdf', label: 'PDF Print', icon: <Icons.Document /> },
                                { id: 'png', label: 'PNG Preview', icon: <Icons.Image /> },
                                { id: 'json', label: 'JSON Data', icon: <Icons.Code /> }
                            ].map(item => (
                                <button
                                    key={item.id}
                                    onClick={() => handleExport(item.id)}
                                    className="dropdown-item"
                                >
                                    <span style={{ color: '#6B7280' }}>{item.icon}</span>
                                    {item.label}
                                </button>
                            ))}
                        </div>
                    )}

                    <button
                        onClick={() => setShowExport(!showExport)}
                        className="tool-button"
                        style={showExport ? { background: '#F3F4F6' } : {}}
                    >
                        Export
                        <span style={{ color: '#6B7280', fontSize: 0, display: 'flex' }}>
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ transform: showExport ? 'rotate(180deg)' : 'none', transition: 'transform 0.15s' }}>
                                <polyline points="6 9 12 15 18 9" />
                            </svg>
                        </span>
                    </button>
                </div>

                {/* Tools Group */}
                <div className="toolbar" style={{ padding: 0, pointerEvents: 'auto' }}>
                    <button onClick={() => handleAction('ZOOM_IN')} className="tool-button icon-only" title="Zoom In">
                        <span style={{ color: '#111827' }}><Icons.Plus /></span>
                    </button>
                    <button onClick={() => handleAction('ZOOM_OUT')} className="tool-button icon-only" title="Zoom Out">
                        <span style={{ color: '#111827' }}><Icons.Minus /></span>
                    </button>
                    <button onClick={() => handleAction('RESET')} className="tool-button" title="Reset View">
                        <span style={{ color: '#6B7280' }}><Icons.Reset /></span>
                        <span style={{ color: '#6B7280' }}>Reset</span>
                    </button>
                </div>

            </div>
        </div>
    )
}
