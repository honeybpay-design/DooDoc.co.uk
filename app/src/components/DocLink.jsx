import { useState } from "react";
import Paperclip from "icon:paperclip";
import { fileUrl } from "../lib/data";

export async function openDocument(doc) {
  const w = window.open("", "_blank");
  try {
    const url = await fileUrl(doc, doc.file);
    if (w) w.location.href = url;
    else window.location.href = url;
  } catch {
    if (w) w.close();
    return false;
  }
  return true;
}

export default function DocLink({ doc, children }) {
  const [failed, setFailed] = useState(false);
  if (!doc) return <span className="text-muted">None</span>;
  return (
    <span>
      <button
        type="button"
        className="inline-flex min-h-8 items-center gap-1.5 font-semibold text-ink underline underline-offset-4 hover:text-navy-600"
        onClick={async () => setFailed(!(await openDocument(doc)))}
      >
        <Paperclip width={15} height={15} aria-hidden="true" />
        {children || "View"}
      </button>
      {failed && <span className="ml-2 text-sm text-red-800">Couldn't open it.</span>}
    </span>
  );
}
