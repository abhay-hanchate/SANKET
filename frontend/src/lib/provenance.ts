/** Mirrors backend/models.py Provenance. Every value shown on screen links to one of these. */
export type SourceKind = 'real' | 'live' | 'computed'

export type Provenance = {
  /** Stable source id, e.g. "osm", "living_atlas", "tomtom_flow" */
  id: string
  /** Proper name of the source, shown as-is (not translated) */
  name: string
  kind: SourceKind
  /** Where a person can verify it */
  url?: string | null
  /** ISO-8601; null/undefined means unknown */
  fetched_at?: string | null
  licence?: string | null
}

/** A source as listed in a screen's ⓘ panel: provenance + what it is used for on that screen. */
export type ScreenSource = Provenance & {
  /** i18n key (under dataSources.usedFor.*) describing what this screen uses it for */
  usedForKey: string
}
