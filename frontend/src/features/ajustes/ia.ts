import type { ProveedorIA } from '../../shared/api/tipos'

export const NOMBRE_PROVEEDOR: Record<ProveedorIA, string> = {
  ninguna: 'Sin IA',
  claude_local: 'Claude en este computador',
  claude_api: 'Claude con tu clave',
}

/** Nombres legibles de las herramientas de Kairo (MCP) que la IA consulta. */
const HERRAMIENTAS: Record<string, string> = {
  kairo_resumen_hoy: 'resumen de hoy',
  kairo_cobertura: 'cobertura',
  kairo_listar_pagos: 'pagos',
  kairo_listar_entradas: 'entradas esperadas',
  kairo_tasa: 'dólar',
  kairo_listar_reglas: 'reglas',
  kairo_listar_propuestas: 'propuestas',
  kairo_ver_propuesta: 'una propuesta',
  kairo_actividad: 'actividad',
  kairo_prueba_historica: 'prueba histórica',
  kairo_simular_escenario: 'simulación',
  kairo_vista_previa_regla: 'vista previa de una regla',
  kairo_proponer_regla: 'regla propuesta',
}

export function nombreHerramienta(h: string): string {
  return HERRAMIENTAS[h] ?? h.replace(/^kairo_/, '').split('_').join(' ')
}
