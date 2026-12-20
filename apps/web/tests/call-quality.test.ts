import { describe, expect, it } from "vitest";
import { callMeasurements, connectionQuality } from "../src/lib/call-quality";

describe("call quality", () => {
  it("uses the worst measured metric", () => {
    expect(connectionQuality({ latency:70, jitter:10, loss:0 })).toEqual({label:"Excellent",bars:4});
    expect(connectionQuality({ latency:150, jitter:10, loss:0 }).label).toBe("Good");
    expect(connectionQuality({ latency:70, jitter:45, loss:0 }).label).toBe("Fair");
    expect(connectionQuality({ latency:70, jitter:10, loss:8 }).label).toBe("Poor");
  });

  it("uses the selected ICE pair and inbound audio samples", () => {
    const rows = new Map([
      ["transport", {type:"transport",selectedCandidatePairId:"selected"}],
      ["unused", {type:"candidate-pair",currentRoundTripTime:0.8}],
      ["selected", {type:"candidate-pair",currentRoundTripTime:0.125}],
      ["audio", {type:"inbound-rtp",kind:"audio",jitter:0.015,packetsReceived:90,packetsLost:2}],
      ["video", {type:"inbound-rtp",kind:"video",jitter:0.08,packetsReceived:40,packetsLost:4}],
    ]);
    expect(callMeasurements(rows as unknown as RTCStatsReport))
      .toEqual({latency:125,jitter:15,received:90,lost:2});
    expect(callMeasurements(new Map() as unknown as RTCStatsReport).latency).toBeUndefined();
  });
});
