import { describe, expect, it } from "vitest";
import { buildDoctorQuery } from "./discovery";
describe("buildDoctorQuery", () => { it("serializes filters and bounds paging", () => { expect(buildDoctorQuery({ q: "Ada", city: "Lahore" }, 0, 100)).toBe("q=Ada&city=Lahore&page=1&page_size=50"); }); it("omits empty filters", () => { expect(buildDoctorQuery({}, 2, 12)).toBe("page=2&page_size=12"); }); });
