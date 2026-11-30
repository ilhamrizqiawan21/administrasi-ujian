import { useCallback, useEffect, useState, type ReactNode } from "react";
import { ScrollText } from "lucide-react";
import {
  LoadingSkeleton,
  StatePanel,
  StatusIndicator,
} from "../../components/ui/Feedback";
import { invokeBridge } from "../../lib/bridge";
import type { AboutAppInfo, LegalTerms } from "./types";

interface AboutPageProps {
  info: AboutAppInfo | null;
}

/**
 * Renders the packaged EULA markdown subset (#, ##, numbered items,
 * paragraphs) as React elements. Text is never injected as HTML.
 */
export function renderTerms(text: string): ReactNode[] {
  const blocks: ReactNode[] = [];
  let list: string[] = [];
  let para: string[] = [];
  const flushList = () => {
    if (list.length) {
      blocks.push(
        <ol key={`ol-${blocks.length}`}>
          {list.map((item, i) => (
            <li key={i}>{item}</li>
          ))}
        </ol>,
      );
      list = [];
    }
  };
  const flushPara = () => {
    if (para.length) {
      blocks.push(<p key={`p-${blocks.length}`}>{para.join(" ")}</p>);
      para = [];
    }
  };
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    const item = /^\d+\.\s+(.*)$/.exec(line);
    if (!line) {
      flushList();
      flushPara();
    } else if (line.startsWith("## ")) {
      flushList();
      flushPara();
      blocks.push(<h3 key={`h-${blocks.length}`}>{line.slice(3)}</h3>);
    } else if (line.startsWith("# ")) {
      flushList();
      flushPara();
      // Page already has a title; the document title is skipped.
    } else if (item) {
      flushPara();
      list.push(item[1]);
    } else {
      flushList();
      para.push(line);
    }
  }
  flushList();
  flushPara();
  return blocks;
}

export function AboutPage({ info }: AboutPageProps) {
  const [terms, setTerms] = useState<LegalTerms | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setTerms(await invokeBridge<LegalTerms>("app.legal"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat syarat penggunaan.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="uc-about">
      <section className="uc-panel">
        <div className="uc-panel-body uc-about-id">
          <div>
            <h2>Ujian Cerdas</h2>
            <p className="uc-sub">
              {info
                ? `Versi ${info.app_version} · Bridge ${info.bridge_version} · ${info.platform}`
                : "Memuat informasi versi…"}
            </p>
          </div>
          <StatusIndicator label="Freeware" tone="success" />
        </div>
      </section>

      <section className="uc-panel" aria-labelledby="eula-title">
        <div className="uc-panel-head">
          <h2 id="eula-title">
            <ScrollText size={16} aria-hidden="true" /> Syarat penggunaan
          </h2>
          {terms && (
            <StatusIndicator
              label={
                terms.eula_status === "approved"
                  ? `Versi ${terms.eula_version}`
                  : `Versi ${terms.eula_version} · draf`
              }
              tone={terms.eula_status === "approved" ? "neutral" : "warning"}
            />
          )}
        </div>
        <div className="uc-panel-body">
          {error ? (
            <StatePanel
              kind="error"
              title="Syarat penggunaan tidak dapat dimuat"
              description={error}
              actionLabel="Coba lagi"
              onAction={() => void load()}
            />
          ) : terms ? (
            <div className="uc-legal">{renderTerms(terms.eula_text)}</div>
          ) : (
            <LoadingSkeleton rows={6} />
          )}
        </div>
      </section>
    </div>
  );
}
