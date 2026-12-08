interface WallClock {
  year: number;
  month: number;
  day: number;
  hour: number;
  minute: number;
}

function partsAt(instant: Date, timezone: string): WallClock {
  const values = new Intl.DateTimeFormat('en-CA', {
    timeZone: timezone,
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).formatToParts(instant);
  const part = (key: Intl.DateTimeFormatPartTypes): number => Number(values.find((item) => item.type === key)?.value);
  return { year: part('year'), month: part('month'), day: part('day'), hour: part('hour'), minute: part('minute') };
}

/** Convert an HTML datetime-local wall time in an IANA zone to a UTC instant.
 * Returns null for invalid zones or nonexistent DST wall times. */
export function wallTimeToUtc(value: string, timezone: string): string | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value);
  if (!match) return null;
  const target: WallClock = {
    year: Number(match[1]), month: Number(match[2]), day: Number(match[3]),
    hour: Number(match[4]), minute: Number(match[5]),
  };
  const targetEpoch = Date.UTC(target.year, target.month - 1, target.day, target.hour, target.minute);
  const validation = new Date(targetEpoch);
  if (validation.getUTCFullYear() !== target.year || validation.getUTCMonth() + 1 !== target.month ||
    validation.getUTCDate() !== target.day || target.hour > 23 || target.minute > 59) return null;

  try {
    let candidate = targetEpoch;
    for (let attempt = 0; attempt < 5; attempt += 1) {
      const actual = partsAt(new Date(candidate), timezone);
      const actualEpoch = Date.UTC(actual.year, actual.month - 1, actual.day, actual.hour, actual.minute);
      const adjusted = candidate + targetEpoch - actualEpoch;
      if (adjusted === candidate) break;
      candidate = adjusted;
    }
    const result = partsAt(new Date(candidate), timezone);
    if (Object.keys(target).some((key) => result[key as keyof WallClock] !== target[key as keyof WallClock])) return null;
    return new Date(candidate).toISOString();
  } catch {
    return null;
  }
}
