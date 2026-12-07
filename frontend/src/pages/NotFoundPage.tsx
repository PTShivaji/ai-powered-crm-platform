import { Link } from "react-router-dom";
import { EmptyState } from "../components/ui/Feedback";

export default function NotFoundPage() {
  return (
    <div className="card">
      <EmptyState
        title="Page not found"
        description="The page you are looking for doesn't exist."
        action={
          <Link to="/" className="text-sm font-medium text-brand-600 hover:underline">
            Back to dashboard
          </Link>
        }
      />
    </div>
  );
}
