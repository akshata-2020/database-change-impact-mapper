import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Boxes,
  ChevronDown,
  CircleHelp,
  Clock3,
  Database,
  FileCode2,
  FileText,
  GitBranch,
  GitCommitHorizontal,
  LayoutDashboard,
  LoaderCircle,
  Network,
  RefreshCw,
  Search,
  Server,
  ShieldAlert,
  ShieldCheck,
  Workflow,
  X,
  CloudUpload,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://localhost:8000";

const navigation = [
  { label: "Overview", icon: LayoutDashboard },
  { label: "Projects", icon: Boxes },
  { label: "Dependencies", icon: GitBranch },
  { label: "Impact Analysis", icon: ShieldAlert },
  { label: "Impact Graph", icon: Network },
  { label: "Analysis History", icon: Clock3 },
];

function getArray(value) {
  return Array.isArray(value) ? value : [];
}

function getObject(value) {
  return value && typeof value === "object" && !Array.isArray(value)
    ? value
    : {};
}

function getSeverity(value) {
  const severity = String(value || "unknown").toLowerCase();
  if (severity.includes("high") || severity.includes("critical")) return "high";
  if (severity.includes("medium") || severity.includes("moderate")) return "medium";
  if (severity.includes("low")) return "low";
  return "unknown";
}

function getFileName(file) {
  return (
    file?.file_path ||
    file?.path ||
    file?.file_name ||
    file?.name ||
    file?.filename ||
    "Unnamed file"
  );
}

function getNodeId(node, index) {
  return String(node?.id ?? node?.node_id ?? node?.name ?? index);
}

function getNodeLabel(node) {
  return (
    node?.label ||
    node?.name ||
    node?.file_path ||
    node?.path ||
    node?.table_name ||
    node?.id ||
    "Dependency"
  );
}

function StatCard({ title, value, subtitle, icon: Icon, color }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span className="stat-title">{title}</span>
        <span className={`stat-icon ${color}`}>
          <Icon size={19} />
        </span>
      </div>
      <div className="stat-value">{value ?? "—"}</div>
      <div className="stat-bottom">
        <span className="stat-subtitle">{subtitle}</span>
      </div>
    </div>
  );
}

function SectionHeader({ title, description, action }) {
  return (
    <div className="section-header">
      <div>
        <h2>{title}</h2>
        <p>{description}</p>
      </div>
      {action}
    </div>
  );
}

function EmptyState({ icon: Icon = Database, title, description }) {
  return (
    <div className="empty-state">
      <div className="empty-icon"><Icon size={25} /></div>
      <h3>{title}</h3>
      <p>{description}</p>
    </div>
  );
}

function SeverityBadge({ value }) {
  const severity = getSeverity(value);
  return (
    <span className={`severity-badge ${severity}`}>
      {value || "Unknown"}
    </span>
  );
}

function DataTable({ columns, rows, emptyTitle, emptyDescription }) {
  if (!rows.length) {
    return (
      <EmptyState
        title={emptyTitle || "No records found"}
        description={emptyDescription || "Run an analysis to populate this section."}
      />
    );
  }

  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.key}>{column.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={row.id ?? row.file_id ?? row.endpoint_id ?? index}>
              {columns.map((column) => (
                <td key={column.key}>
                  {column.render
                    ? column.render(row[column.key], row)
                    : String(row[column.key] ?? "—")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function App() {
  const [activePage, setActivePage] = useState("Overview");
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState("");
  const [analyses, setAnalyses] = useState([]);
  const [analysisId, setAnalysisId] = useState("");
  const [analysis, setAnalysis] = useState(null);
  const [files, setFiles] = useState([]);
  const [dependencies, setDependencies] = useState([]);
  const [apis, setApis] = useState([]);
  const [impacts, setImpacts] = useState([]);
  const [graph, setGraph] = useState({ nodes: [], edges: [] });

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  // Project ZIP upload state
  const [zipFile, setZipFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [fileInputKey, setFileInputKey] = useState(0);

  const selectedProject = projects.find(
    (project) => String(project.id) === String(projectId)
  );

  const request = useCallback(async (path) => {
    const response = await fetch(`${API_BASE_URL}${path}`);

    if (!response.ok) {
      let message = `Request failed (${response.status})`;
      try {
        const body = await response.json();
        message = body.detail || message;
      } catch {
        // Keep the HTTP status message.
      }
      throw new Error(message);
    }

    return response.json();
  }, []);

  const loadProjects = useCallback(async () => {
    const data = await request("/projects");
    const list = getArray(data);
    setProjects(list);

    if (list.length) {
      setProjectId((current) =>
        list.some((project) => String(project.id) === String(current))
          ? current
          : String(list[0].id)
      );
    } else {
      setProjectId("");
      setAnalyses([]);
      setAnalysisId("");
      setAnalysis(null);
      setFiles([]);
      setDependencies([]);
      setApis([]);
      setImpacts([]);
      setGraph({ nodes: [], edges: [] });
    }

    return list;
  }, [request]);

  const loadAnalyses = useCallback(async (id) => {
    if (!id) return;

    const data = await request(`/projects/${id}/analyses`);
    const list = getArray(data);
    setAnalyses(list);

    if (list.length) {
      setAnalysisId((current) =>
        list.some((item) => String(item.id) === String(current))
          ? current
          : String(list[0].id)
      );
    } else {
      setAnalysisId("");
      setAnalysis(null);
      setFiles([]);
      setDependencies([]);
      setApis([]);
      setImpacts([]);
      setGraph({ nodes: [], edges: [] });
    }
  }, [request]);

  const loadAnalysisData = useCallback(async (id) => {
    if (!id) return;

    setLoading(true);
    setError("");

    try {
      const [
        analysisData,
        fileData,
        dependencyData,
        apiData,
        impactData,
        graphData,
      ] = await Promise.all([
        request(`/analyses/${id}`),
        request(`/analyses/${id}/files`),
        request(`/analyses/${id}/dependencies`),
        request(`/analyses/${id}/apis`),
        request(`/analyses/${id}/impacts`),
        request(`/analyses/${id}/graph`),
      ]);

      setAnalysis(getObject(analysisData));
      setFiles(getArray(fileData));
      setDependencies(getArray(dependencyData));
      setApis(getArray(apiData));
      setImpacts(getArray(impactData));

      const graphObject = getObject(graphData);
      setGraph({
        nodes: getArray(graphObject.nodes),
        edges: getArray(graphObject.edges),
      });

      setLastUpdated(new Date());
    } catch (err) {
      setError(err.message || "Could not load analysis data.");
    } finally {
      setLoading(false);
    }
  }, [request]);

  // Upload a ZIP through the website and use the existing backend endpoint.
  const uploadProject = async () => {
    if (!zipFile) {
      setUploadError("Please select a ZIP file first.");
      return;
    }

    if (!zipFile.name.toLowerCase().endsWith(".zip")) {
      setUploadError("Only ZIP files are supported.");
      return;
    }

    setUploading(true);
    setUploadError("");
    setUploadMessage("");

    try {
      const formData = new FormData();
      formData.append("file", zipFile);

      const response = await fetch(`${API_BASE_URL}/projects/upload`, {
        method: "POST",
        body: formData,
      });

      let result;
      try {
        result = await response.json();
      } catch {
        throw new Error("The server returned an invalid response.");
      }

      if (!response.ok) {
        throw new Error(
          result.detail || result.message || "Project upload failed."
        );
      }

      // Refresh the project list, then select the newly uploaded project.
      const updatedProjects = await loadProjects();
      const uploadedProjectId = String(result.project_id);

      if (!updatedProjects.some(
        (project) => String(project.id) === uploadedProjectId
      )) {
        throw new Error(
          "Upload succeeded, but the new project was not returned by the projects API. Refresh and check the Projects list."
        );
      }

      setProjectId(uploadedProjectId);
      setActivePage("Projects");
      setZipFile(null);
      setFileInputKey((current) => current + 1);

      setUploadMessage(
        `Project "${result.project_name}" uploaded successfully. Analysis #${result.analysis_id} was created.`
      );
    } catch (err) {
      setUploadError(err.message || "Something went wrong during upload.");
    } finally {
      setUploading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;

    async function initialize() {
      setLoading(true);
      setError("");

      try {
        await request("/health");
        if (!cancelled) {
          await loadProjects();
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Cannot connect to backend.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    initialize();

    return () => {
      cancelled = true;
    };
  }, [request, loadProjects]);

  useEffect(() => {
    if (projectId) {
      loadAnalyses(projectId).catch((err) => {
        setError(err.message || "Could not load project analyses.");
      });
    }
  }, [projectId, loadAnalyses]);

  useEffect(() => {
    if (analysisId) {
      loadAnalysisData(analysisId);
    }
  }, [analysisId, loadAnalysisData]);

  const summary = getObject(analysis?.summary);
  const rawResults = getObject(analysis?.raw_results);
  const stats = getObject(rawResults?.summary || summary);

  const totalFiles = Number(
    stats.total_files ?? analysis?.total_files ?? files.length
  );

  const sqlFiles = Number(
    stats.sql_files ??
    stats.total_sql_files ??
    files.filter((file) =>
      String(file.file_type || file.type || getFileName(file))
        .toLowerCase()
        .includes("sql")
    ).length
  );

  const totalApis = Number(
    stats.detected_apis ?? stats.total_apis ?? apis.length
  );

  const highImpacts = impacts.filter((impact) =>
    ["high", "critical"].includes(
      getSeverity(impact.severity || impact.impact_severity)
    )
  ).length;

  const mediumImpacts = impacts.filter(
    (impact) =>
      getSeverity(impact.severity || impact.impact_severity) === "medium"
  ).length;

  const lowImpacts = impacts.filter(
    (impact) =>
      getSeverity(impact.severity || impact.impact_severity) === "low"
  ).length;

  const filteredFiles = useMemo(() => {
    const term = search.toLowerCase();
    return files.filter((file) =>
      getFileName(file).toLowerCase().includes(term)
    );
  }, [files, search]);

  const filteredDependencies = useMemo(() => {
    const term = search.toLowerCase();
    return dependencies.filter((item) =>
      JSON.stringify(item).toLowerCase().includes(term)
    );
  }, [dependencies, search]);

  const graphElements = useMemo(() => {
    const nodes = graph.nodes.map((node, index) => ({
      id: getNodeId(node, index),
      position: {
        x: (index % 3) * 260,
        y: Math.floor(index / 3) * 150,
      },
      data: { label: getNodeLabel(node) },
      type: "default",
      className: "impact-flow-node",
    }));

    const ids = new Set(nodes.map((node) => node.id));

    const edges = graph.edges
      .map((edge, index) => {
        const source = String(
          edge.source ?? edge.from ?? edge.source_id ?? ""
        );
        const target = String(
          edge.target ?? edge.to ?? edge.target_id ?? ""
        );

        if (!ids.has(source) || !ids.has(target)) return null;

        return {
          id: String(edge.id ?? `edge-${index}`),
          source,
          target,
          label: edge.relationship || edge.type || "",
          animated: false,
        };
      })
      .filter(Boolean);

    return { nodes, edges };
  }, [graph]);

  const chartData = [
    { name: "Files", value: totalFiles },
    { name: "SQL", value: sqlFiles },
    { name: "Dependencies", value: dependencies.length },
    { name: "APIs", value: totalApis },
    { name: "Impacts", value: impacts.length },
  ];

  const refresh = async () => {
    setLoading(true);
    setError("");

    try {
      const updatedProjects = await loadProjects();
      const currentProjectStillExists = updatedProjects.some(
        (project) => String(project.id) === String(projectId)
      );

      if (currentProjectStillExists) {
        await loadAnalyses(projectId);
      }

      if (analysisId) {
        await loadAnalysisData(analysisId);
      }
    } catch (err) {
      setError(err.message || "Refresh failed.");
      setLoading(false);
    }
  };

  const renderOverview = () => (
    <>
      <SectionHeader
        title="Project Overview"
        description="A real-time view of your database change impact analysis."
        action={
          <button className="outline-button" onClick={refresh}>
            <RefreshCw size={15} /> Refresh data
          </button>
        }
      />

      <div className="stats-grid">
        <StatCard title="Total Files" value={totalFiles} subtitle="Files scanned" icon={FileCode2} color="purple" />
        <StatCard title="SQL Files" value={sqlFiles} subtitle="Schema and migrations" icon={Database} color="blue" />
        <StatCard title="Dependencies" value={dependencies.length} subtitle="Detected relationships" icon={GitBranch} color="cyan" />
        <StatCard title="API Endpoints" value={totalApis} subtitle="Detected endpoints" icon={Server} color="green" />
      </div>

      <div className="overview-grid">
        <div className="panel chart-panel">
          <div className="panel-heading">
            <div>
              <h3>Analysis Breakdown</h3>
              <p>Records found in the selected analysis</p>
            </div>
            <span className="panel-icon"><Activity size={18} /></span>
          </div>

          <div className="chart-area">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
                <defs>
                  <linearGradient id="chartFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#9273ff" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="#9273ff" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#25283a" strokeDasharray="4 4" vertical={false} />
                <XAxis dataKey="name" stroke="#85889b" tickLine={false} axisLine={false} />
                <YAxis stroke="#85889b" tickLine={false} axisLine={false} allowDecimals={false} />
                <Tooltip contentStyle={{ background: "#171a2a", border: "1px solid #343750", borderRadius: 10 }} />
                <Area type="monotone" dataKey="value" stroke="#9273ff" strokeWidth={2.5} fill="url(#chartFill)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel severity-panel">
          <div className="panel-heading">
            <div>
              <h3>Impact Severity</h3>
              <p>Detected change impact distribution</p>
            </div>
            <ShieldAlert size={19} className="muted-icon" />
          </div>

          <div className="severity-list">
            <div className="severity-row">
              <span><i className="dot high-dot" /> High / Critical</span>
              <strong>{highImpacts}</strong>
            </div>
            <div className="severity-row">
              <span><i className="dot medium-dot" /> Medium</span>
              <strong>{mediumImpacts}</strong>
            </div>
            <div className="severity-row">
              <span><i className="dot low-dot" /> Low</span>
              <strong>{lowImpacts}</strong>
            </div>
            <div className="severity-total">
              <span>Total detected impacts</span>
              <strong>{impacts.length}</strong>
            </div>
          </div>

          <div className="severity-note">
            <ShieldCheck size={16} />
            <span>Review high-severity changes before deployment.</span>
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-heading">
          <div>
            <h3>Recently Scanned Files</h3>
            <p>Files discovered in the selected analysis run</p>
          </div>
          <button className="text-button" onClick={() => setActivePage("Projects")}>
            View all <ArrowUpRight size={14} />
          </button>
        </div>

        <DataTable
          rows={files.slice(0, 5)}
          columns={[
            {
              key: "file_path",
              label: "File",
              render: (_, row) => (
                <span className="file-cell">
                  <FileCode2 size={15} />{getFileName(row)}
                </span>
              ),
            },
            {
              key: "file_type",
              label: "Type",
              render: (value, row) => value || row.type || "—",
            },
            {
              key: "status",
              label: "Status",
              render: (value) => (
                <span className="status-text">{value || "Scanned"}</span>
              ),
            },
          ]}
          emptyTitle="No scanned files yet"
          emptyDescription="Your files will appear here after a successful analysis."
        />
      </div>
    </>
  );

  const renderProjects = () => (
    <>
      <SectionHeader
        title="Projects & Files"
        description="Upload your application codebase and inspect its scanned files."
      />

      <div className="panel upload-panel">
        <div className="panel-heading">
          <div>
            <h3>Import a New Project</h3>
            <p>
              Upload your project as a ZIP file. ImpactMapper will scan
              its SQL migrations and supported source code.
            </p>
          </div>
          <span className="panel-icon"><CloudUpload size={20} /></span>
        </div>

        <div
          className="upload-dropzone"
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => {
            event.preventDefault();
            const droppedFile = event.dataTransfer.files?.[0];

            if (droppedFile) {
              setZipFile(droppedFile);
              setUploadError("");
              setUploadMessage("");
            }
          }}
        >
          <div className="upload-icon"><CloudUpload size={30} /></div>
          <h3>Drop your project ZIP here</h3>
          <p>or browse files from your computer</p>

          <input
            key={fileInputKey}
            type="file"
            accept=".zip,application/zip"
            id="project-zip-input"
            className="upload-input"
            onChange={(event) => {
              const selectedFile = event.target.files?.[0] || null;
              setZipFile(selectedFile);
              setUploadError("");
              setUploadMessage("");
            }}
          />

          <label htmlFor="project-zip-input" className="upload-browse-button">
            <FileCode2 size={16} />
            Browse ZIP File
          </label>

          <span className="upload-format">Supported format: ZIP</span>
        </div>

        {zipFile && (
          <div className="selected-file">
            <div className="selected-file-icon"><FileCode2 size={20} /></div>
            <div className="selected-file-info">
              <strong>{zipFile.name}</strong>
              <span>{(zipFile.size / (1024 * 1024)).toFixed(2)} MB</span>
            </div>
            <button
              className="icon-button"
              type="button"
              title="Remove selected file"
              onClick={() => {
                setZipFile(null);
                setFileInputKey((current) => current + 1);
              }}
            >
              <X size={17} />
            </button>
          </div>
        )}

        <div className="upload-footer">
          <div className="upload-hint">
            <ShieldCheck size={16} />
            Your project will be analyzed automatically.
          </div>

          <button
            className="upload-submit-button"
            onClick={uploadProject}
            disabled={!zipFile || uploading}
          >
            {uploading ? (
              <>
                <LoaderCircle size={17} className="spin" />
                Analyzing Project...
              </>
            ) : (
              <>
                <Activity size={17} />
                Upload & Analyze
              </>
            )}
          </button>
        </div>

        {uploading && (
          <div className="upload-progress">
            <div className="upload-progress-bar" />
            <span>Uploading project and generating impact analysis...</span>
          </div>
        )}

        {uploadMessage && (
          <div className="upload-success-message">
            <ShieldCheck size={18} />
            <span>{uploadMessage}</span>
          </div>
        )}

        {uploadError && (
          <div className="upload-error-message">
            <AlertTriangle size={18} />
            <span>{uploadError}</span>
          </div>
        )}
      </div>

      <div className="panel project-summary">
        <div className="project-avatar"><Boxes size={25} /></div>
        <div className="project-info">
          <h3>{selectedProject?.name || "No project selected"}</h3>
          <p>{selectedProject?.root_path || "Upload a project to get started."}</p>
        </div>
        <span className="project-count">{files.length} files in analysis</span>
      </div>

      <div className="panel">
        <div className="panel-heading">
          <div>
            <h3>Scanned Files</h3>
            <p>Search and inspect files discovered by the scanner.</p>
          </div>
          <div className="search-box">
            <Search size={15} />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search files..."
            />
          </div>
        </div>

        <DataTable
          rows={filteredFiles}
          columns={[
            {
              key: "file_path",
              label: "File path",
              render: (_, row) => (
                <span className="file-cell">
                  <FileText size={15} />{getFileName(row)}
                </span>
              ),
            },
            {
              key: "file_type",
              label: "File type",
              render: (value, row) => value || row.type || "—",
            },
            {
              key: "status",
              label: "Status",
              render: (value) => value || "Scanned",
            },
          ]}
        />
      </div>
    </>
  );

  const renderDependencies = () => (
    <>
      <SectionHeader
        title="SQL Dependencies"
        description="Understand which application components depend on database objects."
      />

      <div className="stats-grid compact-stats">
        <StatCard title="Total Dependencies" value={dependencies.length} subtitle="Mapped relationships" icon={GitBranch} color="purple" />
        <StatCard title="SQL Files" value={sqlFiles} subtitle="Database definitions" icon={Database} color="blue" />
        <StatCard title="Source Files" value={files.length} subtitle="Scanned project files" icon={FileCode2} color="cyan" />
      </div>

      <div className="panel">
        <div className="panel-heading">
          <div>
            <h3>Dependency Mapping</h3>
            <p>Relationships extracted from the current analysis.</p>
          </div>
          <div className="search-box">
            <Search size={15} />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search dependencies..."
            />
          </div>
        </div>

        <DataTable
          rows={filteredDependencies}
          columns={[
            {
              key: "source",
              label: "Source",
              render: (value, row) =>
                value || row.source_file || row.file_path || row.source_id || "—",
            },
            {
              key: "target",
              label: "Database object",
              render: (value, row) =>
                value || row.target_table || row.table_name || row.target_id || "—",
            },
            {
              key: "relationship",
              label: "Relationship",
              render: (value, row) =>
                value || row.type || row.dependency_type || "—",
            },
          ]}
          emptyTitle="No dependencies mapped"
          emptyDescription="Dependency relationships will appear when the analysis engine detects them."
        />
      </div>
    </>
  );

  const renderImpacts = () => (
    <>
      <SectionHeader
        title="Impact Analysis"
        description="Review the possible consequences of database schema changes."
      />

      <div className="stats-grid compact-stats">
        <StatCard title="Total Impacts" value={impacts.length} subtitle="Detected impact records" icon={Activity} color="purple" />
        <StatCard title="High Severity" value={highImpacts} subtitle="Needs priority review" icon={AlertTriangle} color="red" />
        <StatCard title="Medium Severity" value={mediumImpacts} subtitle="Review recommended" icon={ShieldAlert} color="orange" />
        <StatCard title="Low Severity" value={lowImpacts} subtitle="Lower priority" icon={ShieldCheck} color="green" />
      </div>

      <div className="panel">
        <div className="panel-heading">
          <div>
            <h3>Detected Impacts</h3>
            <p>Impact details from the selected analysis run.</p>
          </div>
        </div>

        <DataTable
          rows={impacts}
          columns={[
            {
              key: "object",
              label: "Affected object",
              render: (value, row) =>
                value || row.affected_object || row.name || row.file_path || row.table_name || "—",
            },
            {
              key: "severity",
              label: "Severity",
              render: (value, row) => (
                <SeverityBadge value={value || row.impact_severity} />
              ),
            },
            {
              key: "reason",
              label: "Reason",
              render: (value, row) =>
                value || row.description || row.message || row.impact_reason || "—",
            },
          ]}
          emptyTitle="No impact records available"
          emptyDescription="The impact engine has not returned any impact records for this analysis."
        />
      </div>
    </>
  );

  const renderGraph = () => (
    <>
      <SectionHeader
        title="Impact Graph"
        description="Visualize connections between source files and database dependencies."
      />

      <div className="panel graph-panel">
        <div className="panel-heading">
          <div>
            <h3>Dependency Network</h3>
            <p>Drag nodes to explore relationships.</p>
          </div>
          <span className="graph-count">
            {graphElements.nodes.length} nodes · {graphElements.edges.length} edges
          </span>
        </div>

        {graphElements.nodes.length ? (
          <div className="flow-container">
            <ReactFlow
              nodes={graphElements.nodes}
              edges={graphElements.edges}
              fitView
              fitViewOptions={{ padding: 0.25 }}
              proOptions={{ hideAttribution: true }}
            >
              <Background color="#343750" gap={22} />
              <Controls />
              <MiniMap nodeColor="#8063ef" maskColor="rgba(8, 10, 20, 0.7)" />
            </ReactFlow>
          </div>
        ) : (
          <EmptyState
            icon={Network}
            title="Graph data not available"
            description="The graph will appear when the backend returns connected nodes and edges."
          />
        )}
      </div>
    </>
  );

  const renderHistory = () => (
    <>
      <SectionHeader
        title="Analysis History"
        description="Browse analysis runs recorded for the selected project."
      />

      <div className="panel">
        <div className="panel-heading">
          <div>
            <h3>Previous Runs</h3>
            <p>Select an analysis to load its results.</p>
          </div>
          <span className="history-count">{analyses.length} runs</span>
        </div>

        {!analyses.length ? (
          <EmptyState
            icon={Clock3}
            title="No analysis history"
            description="Run your project analyzer to create an analysis record."
          />
        ) : (
          <div className="history-list">
            {analyses.map((item, index) => (
              <button
                className={`history-item ${String(item.id) === String(analysisId) ? "selected" : ""
                  }`}
                key={item.id ?? index}
                onClick={() => {
                  setAnalysisId(String(item.id));
                  setActivePage("Overview");
                }}
              >
                <div className="history-icon">
                  <GitCommitHorizontal size={19} />
                </div>
                <div className="history-details">
                  <strong>Analysis run #{item.id}</strong>
                  <span>
                    {item.created_at ||
                      item.started_at ||
                      item.timestamp ||
                      "Date not provided"}
                  </span>
                </div>
                <span
                  className={`history-status ${String(
                    item.status || "completed"
                  ).toLowerCase()}`}
                >
                  {item.status || "Available"}
                </span>
              </button>
            ))}
          </div>
        )}
      </div>
    </>
  );

  const pageContent = {
    Overview: renderOverview,
    Projects: renderProjects,
    Dependencies: renderDependencies,
    "Impact Analysis": renderImpacts,
    "Impact Graph": renderGraph,
    "Analysis History": renderHistory,
  };

  const hasAnalysisPage = [
    "Overview",
    "Dependencies",
    "Impact Analysis",
    "Impact Graph",
    "Analysis History",
  ].includes(activePage);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Workflow size={23} /></div>
          <div>
            <h1>Impact<span>Mapper</span></h1>
            <p>DATABASE INTELLIGENCE</p>
          </div>
        </div>

        <div className="workspace-label">WORKSPACE</div>
        <div className="workspace-card">
          <div className="workspace-avatar">DM</div>
          <div>
            <strong>Development</strong>
            <span>Personal workspace</span>
          </div>
          <ChevronDown size={15} />
        </div>

        <div className="nav-label">ANALYSIS</div>
        <nav className="navigation">
          {navigation.map(({ label, icon: Icon }) => (
            <button
              key={label}
              className={`nav-item ${activePage === label ? "active" : ""}`}
              onClick={() => {
                setActivePage(label);
                setSearch("");
              }}
            >
              <Icon size={18} />
              <span>{label}</span>
              {label === "Impact Analysis" && highImpacts > 0 && (
                <span className="nav-count">{highImpacts}</span>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="backend-status">
            <span className={`status-indicator ${error ? "offline" : "online"}`} />
            <div>
              <strong>{error ? "Backend unavailable" : "Backend connection"}</strong>
              <span>{error ? "Check API server" : "API connection active"}</span>
            </div>
          </div>
          <div className="sidebar-footer">
            <CircleHelp size={15} />
            Database Change Impact Mapper <span>v1.0</span>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Workspace</span>
            <span>/</span>
            <strong>{activePage}</strong>
          </div>

          <div className="topbar-right">
            <div className="run-selector">
              <label>PROJECT</label>
              <select
                value={projectId}
                onChange={(event) => setProjectId(event.target.value)}
              >
                <option value="">Select project</option>
                {projects.map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="run-selector analysis-selector">
              <label>ANALYSIS RUN</label>
              <select
                value={analysisId}
                onChange={(event) => setAnalysisId(event.target.value)}
              >
                <option value="">Select run</option>
                {analyses.map((item) => (
                  <option key={item.id} value={item.id}>
                    Run #{item.id}
                  </option>
                ))}
              </select>
            </div>

            <button className="icon-button" title="Refresh" onClick={refresh}>
              <RefreshCw size={17} />
            </button>
            <div className="user-avatar">DM</div>
          </div>
        </header>

        <div className="content-area">
          <div className="welcome-row">
            <div>
              <div className="eyebrow">
                <span className="eyebrow-dot" />
                DATABASE CHANGE INTELLIGENCE
              </div>
              <h1>{activePage === "Overview" ? "Good to see you again." : activePage}</h1>
              <p>
                {selectedProject
                  ? `Monitoring ${selectedProject.name} · Track schema changes and application impact.`
                  : "Upload a project or select an existing project to get started."}
              </p>
            </div>

            <div className="last-updated">
              <span className="status-indicator online" />
              {lastUpdated
                ? `Updated ${lastUpdated.toLocaleTimeString()}`
                : "Waiting for data"}
            </div>
          </div>

          {error && (
            <div className="error-banner">
              <AlertTriangle size={18} />
              <div>
                <strong>Unable to load backend data</strong>
                <span>
                  {error}. Make sure FastAPI is running at {API_BASE_URL}.
                </span>
              </div>
              <button onClick={() => setError("")}>
                <X size={17} />
              </button>
            </div>
          )}

          {/* Projects page must remain accessible even when there are zero projects
              or no analysis selected, otherwise a first-time user cannot upload. */}
          {activePage === "Projects" ? (
            renderProjects()
          ) : loading && !analysis && !error ? (
            <div className="loading-state">
              <LoaderCircle className="spin" size={27} />
              <span>Loading project data...</span>
            </div>
          ) : !projects.length && !error ? (
            <div className="panel">
              <EmptyState
                icon={Boxes}
                title="No projects registered"
                description="Open Projects to upload your first project ZIP."
              />
              <button
                className="upload-submit-button"
                onClick={() => setActivePage("Projects")}
              >
                <CloudUpload size={17} />
                Upload your first project
              </button>
            </div>
          ) : hasAnalysisPage && !analysisId ? (
            <div className="panel">
              <EmptyState
                icon={Activity}
                title="No analysis run selected"
                description="Choose a project with an available analysis run to view its results."
              />
            </div>
          ) : (
            <>
              {loading && (
                <div className="refresh-strip">
                  <LoaderCircle className="spin" size={14} />
                  Updating analysis data...
                </div>
              )}
              {(pageContent[activePage] || renderOverview)()}
            </>
          )}
        </div>
      </main>
    </div>
  );
}

export default App;
