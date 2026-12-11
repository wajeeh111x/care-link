import { describe, expect, it, vi } from "vitest";
import { openRecordDialog } from "./history-ui";

describe("medical history add control", () => {
  it("opens locally without submitting or navigating", () => {
    const event = { preventDefault: vi.fn(), stopPropagation: vi.fn() } as unknown as Event;
    const dialog = { showModal: vi.fn() } as unknown as HTMLDialogElement;
    openRecordDialog(event, dialog);
    expect(event.preventDefault).toHaveBeenCalledOnce();
    expect(event.stopPropagation).toHaveBeenCalledOnce();
    expect(dialog.showModal).toHaveBeenCalledOnce();
  });
});
