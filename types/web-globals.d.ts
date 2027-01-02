type DefaultFieldSnapshot =
  | { kind: "checked"; value: boolean }
  | { kind: "value"; value: string };

interface ParamsVersionLike {
  meta: { effective_from: string };
  [key: string]: unknown;
}

interface ParamsBundleLike {
  versions: ParamsVersionLike[];
}

interface DireitosAppState {
  paramsBundle: ParamsBundleLike | null;
  consumidorBundle: Record<string, unknown> | null;
  saudeBundle: Record<string, unknown> | null;
  financeiroBundle: Record<string, unknown> | null;
  tributarioBundle: Record<string, unknown> | null;
  justicaBundle: Record<string, unknown> | null;
  aneelCatalog: Record<string, unknown> | null;
  bcbCatalog: Record<string, unknown> | null;
  membersState: Array<Record<string, unknown>>;
  householdFallback: Record<string, unknown> | null;
  activeCalcKey: string | null;
  webMcpController: Record<string, unknown> | null;
  pinnedScenario: Record<string, unknown> | null;
  includeQrOnPrint: boolean;
  isProgrammaticUpdate: boolean;
  defaultFormSnapshot: Map<string, DefaultFieldSnapshot>;
  recomputeToken: number;
  sharedStore: Record<string, unknown> | null;
  activeReportToolbarEl: HTMLElement | null;
  _reportModalsBound: boolean;
  _membersUiReady: boolean;
  cachedAllowedFieldsByTab: Record<string, string[]> | null;
}

type DynamicModule = Record<string, unknown>;

interface CalcResourceRequirements {
  engines: string[];
  renderers: string[];
  bundles: string[];
}
