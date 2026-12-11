export function openRecordDialog(event: Event, dialog: HTMLDialogElement | null): void {
  event.preventDefault();
  event.stopPropagation();
  dialog?.showModal();
}
