import Upload from "icon:upload";
import ScanText from "icon:scan-text";
import Tags from "icon:tags";
import TrendingUp from "icon:trending-up";
import FileText from "icon:file-text";
import LayoutDashboard from "icon:layout-dashboard";
import Calculator from "icon:calculator";
import Send from "icon:send";
import CalendarClock from "icon:calendar-clock";
import LockKeyhole from "icon:lock-keyhole";
import Laptop from "icon:laptop";
import Bike from "icon:bike";
import Video from "icon:video";
import Hammer from "icon:hammer";
import Store from "icon:store";

const map = {
  upload: Upload,
  "scan-text": ScanText,
  tags: Tags,
  "trending-up": TrendingUp,
  "file-text": FileText,
  "layout-dashboard": LayoutDashboard,
  calculator: Calculator,
  send: Send,
  "calendar-clock": CalendarClock,
  "lock-keyhole": LockKeyhole,
  laptop: Laptop,
  bike: Bike,
  video: Video,
  hammer: Hammer,
  store: Store,
};

export function Icon({ name, size = 22, className = "" }) {
  const C = map[name];
  if (!C) return null;
  return <C width={size} height={size} strokeWidth={2} className={className} aria-hidden="true" />;
}
