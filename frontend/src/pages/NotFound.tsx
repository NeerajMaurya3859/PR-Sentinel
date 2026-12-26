import { Link } from "react-router-dom";
import { EmptyState } from "@/components/states";

export default function NotFound() {
  return (
    <div className="pt-16">
      <EmptyState title="Page not found"><Link to="/" className="underline">Back to the overview</Link></EmptyState>
    </div>
  );
}
