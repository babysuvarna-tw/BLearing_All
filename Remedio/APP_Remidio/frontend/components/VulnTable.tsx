"use client";

import { useState, useMemo } from "react";
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  getFilteredRowModel,
  flexRender,
  createColumnHelper,
  SortingState,
} from "@tanstack/react-table";
import { ExternalLink, ChevronUp, ChevronDown, ChevronsUpDown } from "lucide-react";
import { Vulnerability } from "@/lib/api";
import SeverityBadge, { RiskBadge, StatusBadge } from "@/components/SeverityBadge";

const col = createColumnHelper<Vulnerability>();

const columns = [
  col.accessor("package_name", {
    header: "Package",
    cell: (i) => <span className="font-medium text-white">{i.getValue() ?? "—"}</span>,
  }),
  col.accessor("cve_id", {
    header: "CVE",
    cell: (i) => i.getValue()
      ? <span className="font-mono text-xs text-blue-300">{i.getValue()}</span>
      : <span className="text-slate-600">—</span>,
  }),
  col.accessor("severity", {
    header: "Severity",
    cell: (i) => <SeverityBadge severity={i.getValue()} />,
  }),
  col.accessor("lambda_function_name", {
    header: "Lambda / Asset",
    cell: (i) => <span className="text-slate-300 text-xs font-mono truncate max-w-[160px] block">{i.getValue() ?? "—"}</span>,
  }),
  col.accessor("installed_version", {
    header: "Installed",
    cell: (i) => <span className="font-mono text-slate-300 text-xs">{i.getValue() ?? "—"}</span>,
  }),
  col.accessor("fix_versions", {
    header: "Fix Version",
    cell: (i) => <span className="font-mono text-green-300 text-xs">{i.getValue() ?? "—"}</span>,
  }),
  col.accessor("risk_level", {
    header: "Risk Level",
    cell: (i) => <RiskBadge risk={i.getValue() ?? null} />,
  }),
  col.accessor("remediation_status", {
    header: "Status",
    cell: (i) => <StatusBadge status={i.getValue()} />,
  }),
  col.accessor("pr_url", {
    header: "PR",
    cell: (i) => i.getValue()
      ? (
        <a
          href={i.getValue()!}
          target="_blank"
          rel="noreferrer"
          className="flex items-center gap-1 text-purple-400 hover:text-purple-300 text-xs"
        >
          View PR <ExternalLink className="w-3 h-3" />
        </a>
      )
      : <span className="text-slate-600">—</span>,
  }),
];

export default function VulnTable({ vulnerabilities }: { vulnerabilities: Vulnerability[] }) {
  const [sorting, setSorting] = useState<SortingState>([
    { id: "severity", desc: false },
  ]);
  const [globalFilter, setGlobalFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [severityFilter, setSeverityFilter] = useState("ALL");

  const filtered = useMemo(() => {
    return vulnerabilities.filter((v) => {
      if (statusFilter !== "ALL" && v.remediation_status !== statusFilter) return false;
      if (severityFilter !== "ALL" && v.severity !== severityFilter) return false;
      return true;
    });
  }, [vulnerabilities, statusFilter, severityFilter]);

  const table = useReactTable({
    data: filtered,
    columns,
    state: { sorting, globalFilter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });

  return (
    <div>
      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 mb-4">
        <input
          type="text"
          placeholder="Search packages, CVEs…"
          value={globalFilter}
          onChange={(e) => setGlobalFilter(e.target.value)}
          className="bg-slate-800/60 border border-slate-700/50 rounded-lg px-3 py-1.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-blue-500/40 w-52"
        />
        <FilterSelect
          value={severityFilter}
          onChange={setSeverityFilter}
          options={["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW"]}
          label="Severity"
        />
        <FilterSelect
          value={statusFilter}
          onChange={setStatusFilter}
          options={["ALL", "PENDING", "ANALYZED", "PR_CREATED", "MERGED"]}
          label="Status"
        />
        <span className="text-slate-500 text-sm ml-auto">
          {table.getRowModel().rows.length} of {vulnerabilities.length} vulnerabilities
        </span>
      </div>

      {/* Table */}
      <div className="card overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id} className="border-b border-slate-700/50">
                {hg.headers.map((header) => (
                  <th
                    key={header.id}
                    className="text-left px-4 py-3 text-slate-400 font-medium whitespace-nowrap cursor-pointer hover:text-white select-none"
                    onClick={header.column.getToggleSortingHandler()}
                  >
                    <div className="flex items-center gap-1">
                      {flexRender(header.column.columnDef.header, header.getContext())}
                      {header.column.getCanSort() && (
                        <span className="text-slate-600">
                          {header.column.getIsSorted() === "asc" ? (
                            <ChevronUp className="w-3.5 h-3.5 text-blue-400" />
                          ) : header.column.getIsSorted() === "desc" ? (
                            <ChevronDown className="w-3.5 h-3.5 text-blue-400" />
                          ) : (
                            <ChevronsUpDown className="w-3.5 h-3.5" />
                          )}
                        </span>
                      )}
                    </div>
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.length === 0 && (
              <tr>
                <td colSpan={columns.length} className="text-center text-slate-500 py-12">
                  No vulnerabilities match the current filters.
                </td>
              </tr>
            )}
            {table.getRowModel().rows.map((row) => (
              <tr
                key={row.id}
                className="border-b border-slate-700/20 hover:bg-slate-700/20 transition-colors"
              >
                {row.getVisibleCells().map((cell) => (
                  <td key={cell.id} className="px-4 py-3">
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function FilterSelect({
  value,
  onChange,
  options,
  label,
}: {
  value: string;
  onChange: (v: string) => void;
  options: string[];
  label: string;
}) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="bg-slate-800/60 border border-slate-700/50 rounded-lg px-3 py-1.5 text-sm text-slate-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40"
    >
      {options.map((o) => (
        <option key={o} value={o}>
          {o === "ALL" ? `All ${label}` : o}
        </option>
      ))}
    </select>
  );
}
