import React, { useState } from 'react'
import LeftPanel from './components/LeftPanel/LeftPanel'
import RightPanel from './components/RightPanel/RightPanel'
import CenterPanel from './components/CenterPanel/CenterPanel'


function App() {
    // State
    const [generatedData, setGeneratedData] = useState(null)
    const [lastPayload, setLastPayload] = useState(null)
    const [is3DMode, setIs3DMode] = useState(false)

    // Handlers
    const handleGenerate = (data, payload) => {
        setGeneratedData(data)
        setLastPayload(payload)
    }

    const handleModify = (newData, newPayload) => {
        setGeneratedData(newData)
        setLastPayload(newPayload)
    }

    return (
        <div className="flex flex-col h-full">
            {/* Header */}
            <div style={{ height: 'var(--header-height)', background: 'white', borderBottom: '1px solid var(--border-color)', padding: '0 24px' }} className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                    {/* Logo */}
                    <span style={{ fontSize: 18, fontWeight: 600, color: 'var(--primary)' }}>AutoBlueprint</span>
                </div>
                <div className="flex items-center gap-4">
                    <button
                        onClick={() => setIs3DMode(!is3DMode)}
                        style={{
                            border: 'none', background: 'transparent',
                            color: is3DMode ? 'var(--primary)' : 'var(--text-secondary)',
                            fontWeight: 600, cursor: 'pointer'
                        }}
                    >
                        {is3DMode ? 'Switch to 2D' : 'Switch to 3D'}
                    </button>
                    <div className="flex gap-2 text-secondary">
                        {/* Outline Icons would go here */}
                        <span style={{ fontSize: 20 }}>?</span>
                    </div>
                </div>
            </div>

            {/* Main Content Grid */}
            <div className="flex flex-row" style={{ height: 'calc(100vh - var(--header-height))' }}>

                {/* Left Panel */}
                <div style={{ width: 'var(--width-left)', background: 'white', borderRight: '1px solid var(--border-color)', overflowY: 'auto' }}>
                    <LeftPanel onGenerate={handleGenerate} />
                </div>

                {/* Center Panel */}
                <div style={{ flex: 1, position: 'relative', background: 'white' }}>
                    <CenterPanel data={generatedData} is3D={is3DMode} />
                </div>

                {/* Right Panel */}
                <div style={{ width: 'var(--width-right)', background: 'white', borderLeft: '1px solid var(--border-color)', overflowY: 'auto' }}>
                    <RightPanel currentData={generatedData} lastPayload={lastPayload} onModify={handleModify} />
                </div>
            </div>
        </div>
    )
}

export default App
