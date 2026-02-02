import React, { useRef, useEffect, useState } from 'react'

export default function Canvas2D({ svgString, action }) {
    const [transform, setTransform] = useState({ scale: 1, x: 0, y: 0 })

    useEffect(() => {
        if (!action) return

        switch (action.type) {
            case 'ZOOM_IN':
                setTransform(t => ({ ...t, scale: t.scale * 1.2 }))
                break
            case 'ZOOM_OUT':
                setTransform(t => ({ ...t, scale: Math.max(0.1, t.scale / 1.2) }))
                break
            case 'RESET':
                setTransform({ scale: 1, x: 0, y: 0 })
                break
        }
    }, [action])

    return (
        <div style={{ width: '100%', height: '100%', overflow: 'hidden', display: 'flex', justifyContent: 'center', alignItems: 'center' }}>
            <div
                style={{
                    width: '90%', height: '90%',
                    transform: `translate(${transform.x}px, ${transform.y}px) scale(${transform.scale})`,
                    transition: 'transform 0.2s ease-out',
                    transformOrigin: 'center center'
                }}
                dangerouslySetInnerHTML={{ __html: svgString }}
            />
        </div>
    )
}
