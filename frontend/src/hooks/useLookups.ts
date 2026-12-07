import { customerService, userService } from "../services/crm";
import { useAsync } from "./useAsync";

/** Users available for assignment, as select options. */
export function useUserOptions(enabled = true) {
  const { data } = useAsync(() => (enabled ? userService.list() : Promise.resolve([])), [enabled]);
  return (data ?? []).map((u) => ({ value: u.id, label: u.full_name }));
}

/** Customers as select options. */
export function useCustomerOptions(enabled = true) {
  const { data } = useAsync(() => (enabled ? customerService.list({ sort: "name_asc" }) : Promise.resolve([])), [enabled]);
  return (data ?? []).map((c) => ({ value: c.id, label: c.company ? `${c.name} (${c.company})` : c.name }));
}
