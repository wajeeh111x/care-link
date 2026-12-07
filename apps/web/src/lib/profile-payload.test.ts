import { expect, it } from "vitest";
import { profilePayload } from "./profile-payload";
import { escapeHtml } from "./html";
it("matches nullable profile fields without leaking protected form fields", () => {
  const data = new FormData();
  data.set("full_name", " Synthetic Doctor ");
  data.set("bio", " ");
  data.set("status", "verified");
  data.set("experience_years", "3");
  data.append("consultation_types", "online");
  expect(profilePayload(data)).toMatchObject({full_name:"Synthetic Doctor",bio:null,experience_years:3,consultation_types:["online"]});
  expect(profilePayload(data)).not.toHaveProperty("status");
});
it("escapes API text used in cards and dialogs", () => {
  expect(escapeHtml('<img src=x onerror="alert(1)">')).toBe("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;");
});
