import * as THREE from 'three'
import { shotByName } from '../reel.ts'

/** 示例镜头。到点就接管机位；不归自己的时间什么都不做。 */
export function createCard(camera: THREE.PerspectiveCamera, box: THREE.Mesh) {
  const first = shotByName('01镜')
  const second = shotByName('02镜')
  const material = box.material as THREE.MeshStandardMaterial
  return (t: number) => {
    const shot = t >= second.start ? second : first
    const u = Math.min(1, Math.max(0, (t - shot.start) / shot.duration))
    const yaw = shot === second ? 0.8 : u * 0.5
    camera.position.set(Math.sin(yaw) * 4.2, 1.5, Math.cos(yaw) * 4.2)
    camera.lookAt(0, 0.35, 0)
    material.color.setHex(shot === second ? 0x015eb0 : 0xd7ebf7)
    box.position.y = 0.35 + Math.sin(u * Math.PI) * 0.2
  }
}
