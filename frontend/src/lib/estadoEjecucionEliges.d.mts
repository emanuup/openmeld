export function eligesTecnicoCompletado(
  revision: {
    estado?: string;
    vigente?: boolean;
    completada_en?: string | null;
    informe?: { estado?: string; fecha?: string | null } | null;
  } | null | undefined,
  estadoProyecto: string | null | undefined,
): boolean;
