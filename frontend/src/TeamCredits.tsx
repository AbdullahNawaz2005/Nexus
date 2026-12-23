import { useEffect, useRef, useState } from "react";

function Signature() {
  return <strong>ASZ<span className="signature-dot">.</span></strong>;
}

export function TeamCredits() {
  const [open, setOpen] = useState(false);
  const container = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    function outside(event: PointerEvent | FocusEvent) {
      if (event.target instanceof Node && !container.current?.contains(event.target)) setOpen(false);
    }
    function escape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        trigger.current?.focus();
      }
    }
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);

  return (
    <div className="team-credits" ref={container}>
      <button className="team-signature" type="button" aria-label="ASZ. team credits"
        aria-controls="team-credits-panel" aria-expanded={open} ref={trigger}
        onClick={() => setOpen(value => !value)}>
        <Signature />
      </button>
      <section id="team-credits-panel" className="credits-panel" aria-label="Team credits"
        aria-hidden={!open} inert={!open} data-open={open}>
        <Signature />
        <small>DESIGNED &amp; DEVELOPED BY</small>
        <ul><li>Abdullah Nawaz</li><li>Shuja Ali Kazmi</li><li>Zain Ul Aabdeen</li></ul>
        <b>NUST SEECS</b>
        <div>CS 15-A</div>
      </section>
    </div>
  );
}
