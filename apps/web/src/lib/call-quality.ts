export interface QualitySample {
  latency: number;
  jitter: number;
  loss: number;
}

export function connectionQuality({ latency, jitter, loss }: QualitySample) {
  const classify = (value: number, limits: number[]) =>
    limits.findIndex(limit => value <= limit) + 1 || 4;
  const grade = Math.max(
    classify(latency, [100, 200, 350]),
    classify(jitter, [15, 30, 60]),
    classify(loss, [1, 3, 7]),
  );
  return { label: ["Excellent", "Good", "Fair", "Poor"][grade - 1], bars: 5 - grade };
}

export function callMeasurements(report: RTCStatsReport) {
  let latency: number | undefined;
  let jitter: number | undefined;
  let received = 0;
  let lost = 0;
  let transport: string | undefined;
  report.forEach(row => {
    if (row.type === "transport" && row.selectedCandidatePairId) {
      transport = row.selectedCandidatePairId;
    }
    if (row.type === "inbound-rtp" && (row.kind ?? row.mediaType) === "audio") {
      if (Number.isFinite(row.jitter)) jitter = row.jitter * 1000;
      received += row.packetsReceived ?? 0;
      lost += Math.max(0, row.packetsLost ?? 0);
    }
  });
  const pair = transport ? report.get(transport) : undefined;
  if (Number.isFinite(pair?.currentRoundTripTime)) latency = pair.currentRoundTripTime * 1000;
  return { latency, jitter, received, lost };
}
