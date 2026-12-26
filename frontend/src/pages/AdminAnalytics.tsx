import { useQuery } from "@tanstack/react-query";
import { api, ApiError } from "@/api/client";
import { Card } from "@/components/ui/card";
import { PageHeader, ErrorState } from "@/components/states";

type Overview = { total_users:number; active_users_30d:number; installations:number; connected_repositories:number; analyses:number; completed_analyses:number; failed_analyses:number };
type User = { github_user_id:number; login:string; avatar_url:string|null; first_seen_at:string; last_seen_at:string; repository_count:number };
function Metric({label,value}:{label:string;value:number}) { return <Card className="px-4 py-3"><div className="text-xs text-muted">{label}</div><div className="mt-1 text-2xl font-semibold tabular-nums">{value.toLocaleString()}</div></Card>; }
export default function AdminAnalytics() {
 const summary = useQuery({queryKey:["admin","overview"],queryFn:()=>api<Overview>("/api/admin/overview"),retry:false});
 const users = useQuery({queryKey:["admin","users"],queryFn:()=>api<User[]>("/api/admin/users?limit=100"),retry:false});
 if (summary.error instanceof ApiError && summary.error.status===403) return <><PageHeader title="Admin analytics"/><Card className="p-5">You do not have permission to view product analytics.</Card></>;
 if (summary.error) return <><PageHeader title="Admin analytics"/><Card className="p-4"><ErrorState error={summary.error} retry={()=>summary.refetch()}/></Card></>;
 const d=summary.data;
 return <><PageHeader title="Admin analytics" subtitle="Product-wide usage across PR Sentinel."/>
 {summary.isLoading||!d ? <div className="text-sm text-muted">Loading product metrics…</div> : <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
 <Metric label="Registered users" value={d.total_users}/><Metric label="Active users · 30 days" value={d.active_users_30d}/><Metric label="GitHub installations" value={d.installations}/><Metric label="Connected repositories" value={d.connected_repositories}/><Metric label="Total analyses" value={d.analyses}/><Metric label="Completed / partial" value={d.completed_analyses}/><Metric label="Failed analyses" value={d.failed_analyses}/>
 </div>}
 <Card className="mt-6 overflow-hidden"><div className="border-b border-line px-4 py-3 font-medium">Registered users</div>{users.isLoading?<p className="p-4 text-sm text-muted">Loading users…</p>:users.error?<p className="p-4 text-sm text-muted">Could not load users.</p>:!users.data?.length?<p className="p-4 text-sm text-muted">No registered users yet.</p>:<div className="divide-y divide-line">{users.data.map(u=><div key={u.github_user_id} className="flex items-center gap-3 px-4 py-3 text-sm">{u.avatar_url&&<img src={u.avatar_url} alt="" className="size-8 rounded-full"/>}<div className="min-w-0 flex-1"><div className="font-medium">{u.login}</div><div className="text-xs text-muted">{u.repository_count} repositories · Last seen {new Date(u.last_seen_at).toLocaleString()}</div></div><span className="text-xs text-muted">GitHub ID: {u.github_user_id}</span></div>)}</div>}</Card>
 </>;
}
