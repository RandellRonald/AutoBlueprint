import React, { useState } from 'react'
import './LeftPanel.css'
import { generateBlueprint } from '../../services/api'

export default function LeftPanel({ onGenerate }) {
    // State
    const [plot, setPlot] = useState({ width: 10, length: 15 })
    const [floors, setFloors] = useState(1)

    // Expanded Ground Floor State
    const [groundParams, setGroundParams] = useState({
        bedrooms: 1, kitchen: true, toilets: 1, parking: false,
        // Extended
        public: { living: true, living_size: 'medium', dining: false, hall: false },
        private: { master_bedroom: false, attached_toilets: [] },
        service: { work_area: false, store_room: false, common_toilet: false },
        circulation: { corridor_type: 'minimal', lobby: false },
        external: { sit_out: false, balcony: false, garden: false }
    })

    const [firstParams, setFirstParams] = useState({
        bedrooms: 1, toilets: 1, garden: false
    })

    const [loading, setLoading] = useState(false)
    const [error, setError] = useState(null)

    // Handlers
    const submit = async () => {
        setLoading(true)
        setError(null)
        try {
            // Transform groundParams to match API structure
            const apiGround = {
                bedrooms: groundParams.bedrooms,
                toilets: groundParams.toilets,
                kitchen: groundParams.kitchen,
                parking: groundParams.parking,
                extended: {
                    public: groundParams.public,
                    private: groundParams.private,
                    service: groundParams.service,
                    circulation: groundParams.circulation,
                    external: groundParams.external
                }
            }

            const payload = {
                plot,
                floors,
                rooms: {
                    ground: apiGround,
                    first: floors === 2 ? firstParams : null
                },
                text_constraints: ""
            }
            const result = await generateBlueprint(payload)
            onGenerate(result, payload)
        } catch (e) {
            setError(e.message)
        } finally {
            setLoading(false)
        }
    }

    const Stepper = ({ val, setVal, min = 0, max = 5 }) => (
        <div className="stepper">
            <button className="stepper-btn" onClick={() => setVal(Math.max(min, val - 1))}>-</button>
            <span className="stepper-val">{val}</span>
            <button className="stepper-btn" onClick={() => setVal(Math.min(max, val + 1))}>+</button>
        </div>
    )

    const Toggle = ({ val, setVal, disabled = false }) => (
        <div className={`toggle-switch ${val ? 'active' : ''} ${disabled ? 'disabled' : ''}`}
            onClick={() => !disabled && setVal(!val)}>
            <div className="toggle-thumb" />
        </div>
    )

    // Helper to update extended state
    const updateExt = (section, key, val) => {
        setGroundParams(prev => ({
            ...prev,
            [section]: { ...prev[section], [key]: val }
        }))
    }

    // --- FIX 2 & 3: VALIDATION LOGIC ---
    const isFullCorridorAllowed = groundParams.bedrooms > 1

    const validateInputs = () => {
        if (!groundParams.kitchen) return "Kitchen is required for a functional house."
        if (groundParams.bedrooms < 1) return "At least 1 Bedroom is required."
        if (groundParams.bedrooms <= 1 && groundParams.circulation.corridor_type === 'full') {
            return "Full width corridor is only valid for multiple bedrooms."
        }
        return null
    }

    const validationError = validateInputs()
    const canGenerate = !loading && !validationError

    const plotArea = (plot.width * plot.length).toFixed(1)

    return (
        <div className="flex flex-col">
            <div className="panel-section">
                <div className="section-title">Plot Details</div>
                <div className="flex flex-row gap-2">
                    <div className="flex-1">
                        <label className="label">Width (m)</label>
                        <input type="number" className="w-full" value={plot.width} onChange={e => setPlot({ ...plot, width: parseFloat(e.target.value) })} />
                    </div>
                    <div className="flex-1">
                        <label className="label">Length (m)</label>
                        <input type="number" className="w-full" value={plot.length} onChange={e => setPlot({ ...plot, length: parseFloat(e.target.value) })} />
                    </div>
                </div>
                <div className="flex justify-between items-center mt-3">
                    <span className="label" style={{ marginBottom: 0 }}>Plot Area</span>
                    <span style={{ fontSize: 13, fontWeight: 600 }}>{plotArea} sqm</span>
                </div>
            </div>

            <div className="panel-section">
                <div className="section-title">Floors</div>
                <div className="radio-group">
                    <div className={`radio-pill ${floors === 1 ? 'active' : ''}`} onClick={() => setFloors(1)}>Ground Only</div>
                    <div className={`radio-pill ${floors === 2 ? 'active' : ''}`} onClick={() => setFloors(2)}>G + 1</div>
                </div>
            </div>

            <div className="panel-section">
                <div className="section-title">Ground Floor</div>

                {/* PUBLIC AREAS */}
                <div className="sub-section-header">Public Areas</div>
                <div className="flex flex-col gap-2">
                    <div className="row justify-between" title="Living Room is mandatory for house circulation">
                        <span className="label">Living Room</span>
                        <Toggle val={true} setVal={() => { }} disabled={true} />
                    </div>
                    <div className="row justify-between">
                        <span className="label">Size</span>
                        <select className="select-sm" value={groundParams.public.living_size} onChange={e => updateExt('public', 'living_size', e.target.value)}>
                            <option value="small">Small</option>
                            <option value="medium">Medium</option>
                            <option value="large">Large</option>
                        </select>
                    </div>
                    <div className="row justify-between">
                        <span className="label">Dining Area</span>
                        <Toggle val={groundParams.public.dining} setVal={v => updateExt('public', 'dining', v)} />
                    </div>
                </div>

                {/* PRIVATE AREAS */}
                <div className="sub-section-header mt-3">Private Areas</div>
                <div className="flex flex-col gap-2">
                    <div className="row justify-between">
                        <span className="label">Bedrooms</span>
                        <Stepper val={groundParams.bedrooms} setVal={v => setGroundParams({ ...groundParams, bedrooms: v })} />
                    </div>
                    <div className="row justify-between">
                        <span className="label">Master Bed</span>
                        <Toggle val={groundParams.private.master_bedroom} setVal={v => updateExt('private', 'master_bedroom', v)} />
                    </div>
                    <div className="row justify-between">
                        <span className="label">Toilets (Count)</span>
                        <Stepper val={groundParams.toilets} setVal={v => setGroundParams({ ...groundParams, toilets: v })} />
                    </div>
                </div>

                {/* SERVICE AREAS */}
                <div className="sub-section-header mt-3">Service Areas</div>
                <div className="flex flex-col gap-2">
                    <div className="row justify-between">
                        <span className="label">Kitchen</span>
                        <Toggle val={groundParams.kitchen} setVal={v => setGroundParams({ ...groundParams, kitchen: v })} />
                    </div>
                    <div className="row justify-between">
                        <span className="label">Work Area</span>
                        <Toggle val={groundParams.service.work_area} setVal={v => updateExt('service', 'work_area', v)} />
                    </div>
                    <div className="row justify-between">
                        <span className="label">Store Room</span>
                        <Toggle val={groundParams.service.store_room} setVal={v => updateExt('service', 'store_room', v)} />
                    </div>
                </div>

                {/* CIRCULATION */}
                <div className="sub-section-header mt-3">Circulation</div>
                <div className="flex flex-col gap-2">
                    <div className="row justify-between">
                        <span className="label">Corridor</span>
                        <div className="flex flex-col items-end">
                            <select
                                className="select-sm"
                                value={groundParams.circulation.corridor_type}
                                onChange={e => updateExt('circulation', 'corridor_type', e.target.value)}
                            >
                                <option value="minimal">Minimal</option>
                                <option value="full" disabled={!isFullCorridorAllowed}>Full Width</option>
                            </select>
                        </div>
                    </div>
                    {/* Inline Helper Text for Corridor */}
                    {!isFullCorridorAllowed && (
                        <div style={{ fontSize: 10, color: 'var(--text-secondary)', textAlign: 'right', marginTop: -4 }}>
                            req. bedrooms {'>'} 1
                        </div>
                    )}
                </div>
                {/* EXTERNAL */}
                <div className="sub-section-header mt-3">External</div>
                <div className="flex flex-col gap-2">
                    <div className="row justify-between">
                        <span className="label">Parking</span>
                        <Toggle val={groundParams.parking} setVal={v => setGroundParams({ ...groundParams, parking: v })} />
                    </div>
                    <div className="row justify-between">
                        <span className="label">Sit Out</span>
                        <Toggle val={groundParams.external.sit_out} setVal={v => updateExt('external', 'sit_out', v)} />
                    </div>
                </div>
            </div>

            {floors === 2 && (
                <div className="panel-section">
                    <div className="section-title">First Floor</div>
                    {/* Simplified for now, just preserving original fields */}
                    <div className="flex flex-col gap-3">
                        <div className="row justify-between">
                            <span className="label">Bedrooms</span>
                            <Stepper val={firstParams.bedrooms} setVal={v => setFirstParams({ ...firstParams, bedrooms: v })} />
                        </div>
                        <div className="row justify-between">
                            <span className="label">Toilets</span>
                            <Stepper val={firstParams.toilets} setVal={v => setFirstParams({ ...firstParams, toilets: v })} />
                        </div>
                        <div className="row justify-between">
                            <span className="label">Garden/Terrace</span>
                            <Toggle val={firstParams.garden} setVal={v => setFirstParams({ ...firstParams, garden: v })} />
                        </div>
                    </div>
                </div>
            )}

            <div className="panel-section">
                <button className="btn-primary w-full" onClick={submit} disabled={!canGenerate}>
                    {loading ? 'Generating...' : 'Generate Blueprint'}
                </button>
                {/* Validation Error OR Backend Error */}
                {validationError && <div style={{ color: 'orange', fontSize: 12, marginTop: 8 }}>{validationError}</div>}
                {error && <div style={{ color: 'var(--error)', fontSize: 12, marginTop: 8 }}>{error}</div>}
            </div>
        </div>
    )
}
