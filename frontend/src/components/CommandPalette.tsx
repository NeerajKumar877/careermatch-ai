import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  Bookmark,
  Brain,
  Briefcase,
  Compass,
  FlaskConical,
  MessageSquare,
  Search,
  SlidersHorizontal,
  User,
  X,
} from "lucide-react";

interface CommandItem {
  id: string;
  label: string;
  group: string;
  path: string;
  icon: typeof Compass;
}

const COMMANDS: CommandItem[] = [
  { id: "discover", label: "Discover Jobs", group: "Workspace", path: "/", icon: Compass },
  { id: "assistant", label: "Career Assistant", group: "Workspace", path: "/assistant", icon: MessageSquare },
  { id: "saved", label: "Saved Jobs", group: "Workspace", path: "/saved", icon: Bookmark },
  { id: "applications", label: "Applications Tracker", group: "Workspace", path: "/applications", icon: Briefcase },
  { id: "profile", label: "My Profile", group: "Personal", path: "/profile", icon: User },
  { id: "preferences", label: "Preferences & Agent Memory", group: "Personal", path: "/preferences", icon: Brain },
  { id: "playground", label: "Search Playground", group: "Developer", path: "/playground", icon: SlidersHorizontal },
  { id: "evaluation", label: "Evaluation Metrics", group: "Developer", path: "/evaluation", icon: FlaskConical },
  { id: "status", label: "System Status", group: "Developer", path: "/status", icon: Activity },
];

export function CommandPalette({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);
  const navigate = useNavigate();

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return COMMANDS;
    return COMMANDS.filter(
      (c) => c.label.toLowerCase().includes(q) || c.group.toLowerCase().includes(q)
    );
  }, [query]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      setQuery("");
      setSelectedIndex(0);
      dialog.showModal();
      inputRef.current?.focus();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  // Fallback light-dismiss for browsers without <dialog closedby="any">
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog || "closedBy" in HTMLDialogElement.prototype) return;
    let pressedOutside = false;
    const outside = (e: PointerEvent) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    const onDown = (e: PointerEvent) => {
      pressedOutside = outside(e);
    };
    const onUp = (e: PointerEvent) => {
      if (pressedOutside && outside(e)) onClose();
    };
    dialog.addEventListener("pointerdown", onDown);
    dialog.addEventListener("pointerup", onUp);
    return () => {
      dialog.removeEventListener("pointerdown", onDown);
      dialog.removeEventListener("pointerup", onUp);
    };
  }, [onClose]);

  const handleSelect = (item: CommandItem) => {
    navigate(item.path);
    onClose();
  };

  return (
    <dialog
      ref={dialogRef}
      {...({ closedby: "any" } as Record<string, string>)}
      aria-labelledby="command-palette-title"
      onClose={onClose}
      className="m-auto w-[min(540px,92vw)] rounded-lg border border-[#E3E6E8] bg-white p-0 text-[#202124] shadow-lg"
    >
      <div className="flex items-center justify-between border-b border-[#E3E6E8] px-3 py-2.5">
        <h1 id="command-palette-title" className="visually-hidden">
          Command Palette
        </h1>
        <div className="flex flex-1 items-center gap-2">
          <Search className="h-4 w-4 text-[#687078]" aria-hidden="true" />
          <input
            ref={inputRef}
            type="search"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedIndex(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setSelectedIndex((i) => Math.min(filtered.length - 1, i + 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setSelectedIndex((i) => Math.max(0, i - 1));
              } else if (e.key === "Enter" && filtered[selectedIndex]) {
                e.preventDefault();
                handleSelect(filtered[selectedIndex]);
              }
            }}
            placeholder="Jump to workspace view or tool..."
            aria-label="Command palette search"
            className="w-full bg-transparent text-sm text-[#202124] placeholder:text-[#687078] focus:outline-none"
          />
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close command palette"
          className="rounded p-1 text-[#687078] hover:bg-[#F5F6F7] hover:text-[#202124]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <div className="max-h-72 overflow-y-auto p-1.5">
        {filtered.length === 0 ? (
          <p className="px-3 py-6 text-center text-xs text-[#687078]">
            No matching navigation commands.
          </p>
        ) : (
          <ul className="space-y-0.5">
            {filtered.map((item, idx) => {
              const Icon = item.icon;
              const active = idx === selectedIndex;
              return (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => handleSelect(item)}
                    className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm transition-colors ${
                      active
                        ? "bg-[#285C48]/10 text-[#204A3B]"
                        : "text-[#202124] hover:bg-[#F5F6F7]"
                    }`}
                  >
                    <span className="flex items-center gap-2.5">
                      <Icon className="h-4 w-4 text-[#687078]" aria-hidden="true" />
                      <span className="font-medium">{item.label}</span>
                    </span>
                    <span className="text-xs text-[#687078]">{item.group}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <div className="flex items-center justify-between border-t border-[#E3E6E8] bg-[#F8F9FA] px-3 py-1.5 text-[11px] text-[#687078]">
        <span>Use Up/Down arrows and Enter to navigate</span>
        <span>Esc to close</span>
      </div>
    </dialog>
  );
}
