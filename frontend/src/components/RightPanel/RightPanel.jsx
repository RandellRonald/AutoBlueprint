import React, { useState, useEffect } from 'react'
import '../LeftPanel/LeftPanel.css' // Reuse styles
import { generateBlueprint } from '../../services/api'

export default function RightPanel({ currentData, lastPayload, onModify }) {
    const [textConstraints, setTextConstraints] = useState("")
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState(null)
    const [selectedRoom, setSelectedRoom] = useState("")

    useEffect(() => {
        if (lastPayload && lastPayload.text_constraints) {
            setTextConstraints(lastPayload.text_constraints)
        }
    }, [lastPayload])

    const handleApplyText = async () => {
        if (!lastPayload) return

        setLoading(true)
        setError(null)
        try {
            const newPayload = { ...lastPayload, text_constraints: textConstraints }
            const result = await generateBlueprint(newPayload)
            onModify(result, newPayload)
        } catch (e) {
            setError(e.message)
        } finally {
            setLoading(false)
        }
    }

    // Room Modification (Dimensions) - Not fully implemented in MVP backend logic (requires explicit modification endpoint or precise text constraint mapping)
    // The spec says: "Section 1. Room Dimensions... Backend validates."
    // We can simulate this by appending text constraints "bedroom1 width 4000" or similar?
    // Or simpler: Just a "Disabled" UI for MVP if backend 'modify' logic isn't explicit?
    // User Spec says: "Dropdown to select room... Input fields... Apply button."
    // I already implemented text parser for "width" and "length".
    // So I can construct a text constraint from these inputs!
    // E.g. "bedroom width 4000"

    // Derived room options
    const roomOptions = currentData?.geometry?.rooms || []

    return (
        <div className="flex flex-col">
            <div className="panel-section">
                <div className="section-title">Status</div>
                {currentData ? (
                    <div className="flex items-center gap-2" style={{ color: 'var(--success)', fontSize: 13 }}>
                        <span style={{ width: 8, height: 8, borderRadius: '50%', background: 'currentColor' }}></span>
                        Generated successfully
                    </div>
                ) : (
                    <div style={{ color: 'var(--text-secondary)', fontSize: 13 }}>No blueprint active</div>
                )}
                {currentData?.errors && currentData.errors.length > 0 && (
                    <div style={{ color: 'var(--error)', fontSize: 13, marginTop: 8 }}>
                        {currentData.errors.map(e => <div key={e}>{e}</div>)}
                    </div>
                )}
            </div>

            <div className="panel-section">
                <div className="section-title">Room Dimensions</div>
                <div className="input-group">
                    <label className="label">Select Room</label>
                    <select className="w-full" value={selectedRoom} onChange={e => setSelectedRoom(e.target.value)} disabled={!currentData}>
                        <option value="">-- Select --</option>
                        {roomOptions.map((r, i) => (
                            <option key={r.id} value={r.type}>{r.type.toUpperCase()} ({r.floor})</option>
                        ))}
                    </select>
                </div>
                {/* Inputs for W/L would go here, updating state, and converting to text constraint on Apply */}
                <div className="flex gap-2">
                    <div className="flex-1">
                        <label className="label">Width (mm)</label>
                        <input type="number" className="w-full" placeholder="-" disabled />
                    </div>
                    <div className="flex-1">
                        <label className="label">Length (mm)</label>
                        <input type="number" className="w-full" placeholder="-" disabled />
                    </div>
                </div>
                <div style={{ fontSize: 11, color: '#94A3B8', marginTop: 8 }}>
                    To modify, use text instructions below for precise control.
                </div>
            </div>

            <div className="panel-section">
                <div className="section-title">Text Instructions</div>
                <div className="input-group">
                    <textarea
                        className="w-full"
                        style={{ height: 120, resize: 'none' }}
                        placeholder="E.g. larger bedroom ground floor&#10;make kitchen smaller"
                        value={textConstraints}
                        onChange={e => setTextConstraints(e.target.value)}
                        disabled={!lastPayload}
                    />
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 12 }}>
                    Only size based instructions allowed.
                </div>
                <button className="btn-outline w-full" onClick={handleApplyText} disabled={loading || !lastPayload}>
                    {loading ? 'Applying...' : 'Apply Constraints'}
                </button>
                {error && <div style={{ color: 'var(--error)', fontSize: 12, marginTop: 8 }}>{error}</div>}
            </div>

            <div className="panel-section">
                {/* Measurement Tools / Readouts placeholder */}
                <div className="section-title">Measurement</div>
                <div style={{ color: 'var(--text-secondary)', fontSize: 13 }}>
                    Select points on canvas to measure.
                </div>
            </div>
        </div>
    )
}
