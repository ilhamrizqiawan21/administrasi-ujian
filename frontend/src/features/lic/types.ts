export type Distribution = "freeware";
export type EulaStatus = "draft" | "approved";

export interface LegalTerms {
  distribution: Distribution;
  eula_version: string;
  eula_status: EulaStatus;
  eula_text: string;
}

export interface AboutAppInfo {
  app_version: string;
  bridge_version: string;
  platform: string;
  distribution?: Distribution;
}
