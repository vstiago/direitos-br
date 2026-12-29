/**
 * Barrel de compatibilidade retroativa para web/engine.js.
 * Reexporta a infraestrutura core (BigInt Zero-PII) e os módulos de domínio em web/engines/.
 */

export {
  AVISO_LEGAL,
  FORBIDDEN_PII_KEYS,
  assertZeroPii,
  evaluateJecRouting,
  formatBrlFromCents,
  formatBrlStr,
  fromCents,
  fromScaled,
  loadParams,
  parseDecimalParts,
  toCents,
  toScaled,
} from "./engines/core.js";

export {
  evaluateBpcLoas,
  evaluateBolsaFamilia,
  runCheckup,
  simulateBolsaFamiliaJobTransition,
} from "./engines/familia_social.js";

export {
  evaluateAbonoSalarial,
  evaluateFgtsSaqueAniversario,
  evaluateIncapacidadeTemporaria,
  evaluateInssRetirement,
  evaluatePensaoMorte,
  evaluateSalarioMaternidade,
  evaluateSeguroDesemprego,
} from "./engines/trabalho_inss.js";

export {
  computeInssProgressivo,
  computeIrrf2026,
  evaluateComparadorCltPj,
  evaluateDecimoTerceiro,
  evaluateFerias,
  evaluateMei,
  evaluateRescisaoClt,
  evaluateSalarioLiquido,
} from "./engines/clt_renda.js";

export {
  evaluateAcredita,
  evaluateMcmv,
  evaluateMoveBrasil,
  evaluatePaa,
  evaluatePronaf,
  evaluateReformaCasaBrasil,
} from "./engines/habitacao_campo_credito.js";

export {
  evaluateCnhSocial,
  evaluateIsencaoVeiculoPcd,
  evaluatePasseLivrePcd,
  evaluatePeDeMeiaLicenciaturas,
  evaluateProuniFies,
  evaluateSeguroDefeso,
} from "./engines/educacao_pcd_cidadania.js";

export { evaluateAneelTarifaBranca } from "./engines/consumidor.js";
