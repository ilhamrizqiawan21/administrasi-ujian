/* Stage-based information architecture ("Meja Panitia", DESIGN_SYSTEM.md).
   Single source for rail, pane, breadcrumb, page title and eyebrow. */

export type StageId =
  | "ringkasan"
  | "persiapan"
  | "jadwal"
  | "harih"
  | "dokumen"
  | "laporan"
  | "sistem";

export interface PageDef {
  route: string;
  label: string;
  title: string;
  description?: string;
}

export interface PaneSection {
  label?: string;
  pages: PageDef[];
}

export interface StageDef {
  id: StageId;
  number: string;
  label: string;
  sections: PaneSection[];
}

export const STAGES: StageDef[] = [
  {
    id: "ringkasan",
    number: "01",
    label: "Ringkasan",
    sections: [
      {
        pages: [
          { route: "/", label: "Hari ini", title: "Hari ini" },
          { route: "/events", label: "Kegiatan ujian", title: "Kegiatan ujian" },
        ],
      },
    ],
  },
  {
    id: "persiapan",
    number: "02",
    label: "Persiapan",
    sections: [
      {
        label: "Master data",
        pages: [
          { route: "/master/siswa", label: "Siswa", title: "Siswa" },
          { route: "/master/guru", label: "Guru & staf", title: "Guru & staf" },
          { route: "/master/kelas", label: "Kelas", title: "Kelas" },
          { route: "/master/mapel", label: "Mata pelajaran", title: "Mata pelajaran" },
          { route: "/master/ruang", label: "Ruang", title: "Ruang" },
          { route: "/master/kualitas", label: "Kualitas data", title: "Kualitas data" },
        ],
      },
      {
        label: "Kepanitiaan",
        pages: [
          { route: "/committee", label: "Struktur panitia", title: "Struktur panitia" },
          { route: "/committee/program", label: "Program kerja", title: "Program kerja" },
          { route: "/committee/rapat", label: "Rapat", title: "Rapat & notulen" },
          {
            route: "/committee/ttd",
            label: "Penanda tangan",
            title: "Penanda tangan",
          },
          { route: "/tasks", label: "Tugas & tenggat", title: "Tugas & tenggat" },
        ],
      },
      {
        label: "Perangkat soal",
        pages: [
          { route: "/expedition", label: "Ekspedisi soal", title: "Ekspedisi soal" },
        ],
      },
    ],
  },
  {
    id: "jadwal",
    number: "03",
    label: "Jadwal",
    sections: [
      {
        pages: [
          { route: "/timetable", label: "Jadwal ujian", title: "Jadwal ujian" },
          { route: "/seating", label: "Denah ruang", title: "Denah ruang" },
          {
            route: "/invigilation",
            label: "Jadwal pengawas",
            title: "Jadwal pengawas",
          },
        ],
      },
    ],
  },
  {
    id: "harih",
    number: "04",
    label: "Hari-H",
    sections: [
      {
        pages: [
          { route: "/execution", label: "Monitoring", title: "Monitoring & berita acara" },
          { route: "/execution/presensi", label: "Presensi", title: "Presensi peserta" },
          {
            route: "/execution/petugas",
            label: "Presensi petugas",
            title: "Presensi pengawas & panitia",
          },
          { route: "/execution/insiden", label: "Insiden & susulan", title: "Insiden & ujian susulan" },
        ],
      },
    ],
  },
  {
    id: "dokumen",
    number: "05",
    label: "Dokumen",
    sections: [
      {
        pages: [
          { route: "/documents", label: "Pusat dokumen", title: "Pusat dokumen" },
          { route: "/templates", label: "Studio template", title: "Studio template" },
        ],
      },
    ],
  },
  {
    id: "laporan",
    number: "06",
    label: "Laporan",
    sections: [
      {
        label: "Anggaran",
        pages: [
          { route: "/finance", label: "RAB & realisasi", title: "RAB & realisasi" },
          { route: "/finance/kas", label: "Buku kas", title: "Buku kas" },
          { route: "/finance/honor", label: "Honorarium", title: "Honorarium" },
        ],
      },
      {
        label: "Pelaporan",
        pages: [
          { route: "/lpj", label: "LPJ", title: "Laporan pertanggungjawaban" },
          { route: "/archive", label: "Arsip", title: "Arsip & retensi" },
        ],
      },
    ],
  },
  {
    id: "sistem",
    number: "",
    label: "Sistem",
    sections: [
      {
        pages: [
          { route: "/pengaturan", label: "Pengaturan", title: "Pengaturan lembaga" },
          { route: "/backup", label: "Backup & pemulihan", title: "Backup & pemulihan" },
          { route: "/tentang", label: "Tentang", title: "Tentang aplikasi" },
          { route: "/diagnostik", label: "Diagnostik", title: "Diagnostik runtime" },
        ],
      },
    ],
  },
];

/** Old flat routes kept working (bookmarks, in-page links). */
const ALIASES: Record<string, string> = { "/master": "/master/siswa" };

export function normalizeRoute(route: string): string {
  return ALIASES[route] ?? route;
}

export interface ResolvedPage {
  stage: StageDef;
  page: PageDef;
  section?: string;
}

export function resolvePage(route: string): ResolvedPage {
  const target = normalizeRoute(route);
  for (const stage of STAGES) {
    for (const section of stage.sections) {
      const page = section.pages.find((p) => p.route === target);
      if (page) return { stage, page, section: section.label };
    }
  }
  return { stage: STAGES[0], page: STAGES[0].sections[0].pages[0] };
}

export function firstPageOf(stage: StageDef): string {
  return stage.sections[0].pages[0].route;
}
