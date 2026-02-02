import React, { useEffect } from 'react'
import { Canvas, useThree } from '@react-three/fiber'
import { OrbitControls, Environment } from '@react-three/drei'

function WallMesh({ wall }) {
    // Wall: start_x, start_y, end_x, end_y, thickness
    // Convert to Three.js coordinates (X, Z plane usually, Y up)
    // Backend: X, Y. Y is likely 'down' in 2D or just Y.
    // Let's map Backend Y -> 3D Z.

    // Scale down from mm to meters for Three.js (1 unit = 1 meter generally better for lighting)?
    // Or keep mm and set camera far. 
    // Let's use Meters. 1000mm = 1 unit.

    const sx = wall.start_x / 1000
    const sz = wall.start_y / 1000
    const ex = wall.end_x / 1000
    const ez = wall.end_y / 1000
    const thickness = wall.thickness / 1000
    const height = 3.0 // 3 meters fixed height

    // Calculate position and length
    const dx = ex - sx
    const dz = ez - sz
    const length = Math.sqrt(dx * dx + dz * dz)
    const angle = Math.atan2(dz, dx)

    // Center point
    const cx = (sx + ex) / 2
    const cz = (sz + ez) / 2

    return (
        <mesh position={[cx, height / 2, cz]} rotation={[0, -angle, 0]}>
            <boxGeometry args={[length, height, thickness]} />
            <meshStandardMaterial color="#e5e7eb" />
        </mesh>
    )
}

function FloorMesh({ walls }) {
    // Generate a floor plane based on bounds
    // Simple verification
    if (!walls || walls.length === 0) return null

    return (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.01, 0]}>
            <planeGeometry args={[100, 100]} />
            <meshStandardMaterial color="#f8fafc" />
        </mesh>
    )
}

function CameraHandler({ action }) {
    const controls = useThree((state) => state.controls)

    useEffect(() => {
        if (!action || !controls) return

        // OrbitControls implementation detail:
        // .dollyIn(scale) -> moves closer (zoom in)
        // .dollyOut(scale) -> moves further (zoom out)
        // .reset() -> resets to initial position

        switch (action.type) {
            case 'ZOOM_IN':
                controls.dollyIn(1.1)
                break
            case 'ZOOM_OUT':
                controls.dollyOut(1.1)
                break
            case 'RESET':
                controls.reset()
                break
        }
        controls.update()

    }, [action, controls])

    return null
}

export default function Canvas3D({ geometry, action }) {
    if (!geometry || !geometry.walls) return null

    // Calculate center to center camera
    // Naive auto-center

    return (
        <div style={{ width: '100%', height: '100%' }}>
            <Canvas camera={{ position: [10, 10, 10], fov: 50 }}>
                <ambientLight intensity={0.5} />
                <directionalLight position={[10, 20, 10]} intensity={1} castShadow />
                <OrbitControls makeDefault />
                <CameraHandler action={action} />

                <Environment preset="city" />

                <group>
                    {geometry.walls.map((w, i) => (
                        <WallMesh key={i} wall={w} />
                    ))}
                    <FloorMesh walls={geometry.walls} />
                </group>

                <gridHelper args={[100, 100]} />
            </Canvas>
        </div>
    )
}
