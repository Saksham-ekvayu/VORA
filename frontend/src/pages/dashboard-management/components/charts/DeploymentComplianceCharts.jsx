import {
  PieChart,
  Pie,
  Cell,
  BarChart,
  LineChart,
  Line,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  Label,
  LabelList,
} from "recharts";
import CardWrapper from "@/components/custom/CardWrapper";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { Link } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import { useDashboardAnalytics } from "../../hooks/useDashboardAnalytics";
import {
  getComplianceRunHistory,
  getDeploymentComplianceChartsData,
} from "@/services/dashboardService";
import { Skeleton } from "@/components/ui/skeleton";
import Icon from "@/components/custom/icon/Icon";
import {
  LABELS,
  STATUS_COMPLIANT,
  STATUS_NOT_ASSESSED,
  STATUS_NOT_COMPLIANT,
} from "@/utils/commonUtils";

const CustomTooltip = ({ active, payload, label, isPercentage }) => {
  if (active && payload?.length) {
    // If the label is an ISO string, format it
    let displayTitle = label?.includes("T")
      ? formatDateWithMonthNameAndTime(label)
      : label;
    let displaySubtitle = null;

    const firstItem = payload[0].payload;
    if (
      firstItem?.name &&
      firstItem.frameworkVersion &&
      !label?.includes("T")
    ) {
      displayTitle = firstItem.name;
      if (firstItem.packageVersion) {
        displaySubtitle = `${firstItem.frameworkVersion}, v${firstItem.packageVersion}`;
      } else {
        displaySubtitle = `${firstItem.frameworkVersion}`;
      }
    }

    return (
      <div className="bg-card border border-border p-2.5 rounded shadow-xl min-w-36 animate-in fade-in zoom-in-95 duration-200">
        {(displayTitle || displaySubtitle) && (
          <div className="font-semibold text-foreground text-xs border-b border-border pb-1.5 mb-1.5 flex flex-col">
            {displayTitle && <span>{displayTitle}</span>}
            {displaySubtitle && (
              <span className="text-muted-foreground font-normal mt-0.5">
                {displaySubtitle}
              </span>
            )}
          </div>
        )}
        <div className="flex flex-col gap-1.5">
          {payload.map((entry, index) => (
            <div
              key={`${entry.name}-${index}`}
              className="flex items-center justify-between text-xs"
            >
              <div className="flex items-center gap-1.5">
                <span
                  className="w-2.5 h-2.5 rounded shadow-sm"
                  style={{
                    backgroundColor:
                      entry.color ||
                      entry.payload?.color ||
                      entry.payload?.fill ||
                      entry.stroke,
                  }}
                />
                <div className="flex flex-col">
                  <span className="text-muted-foreground font-medium">
                    {entry.name}
                  </span>
                </div>
              </div>
              <span className="font-bold text-foreground ml-3">
                {isPercentage && typeof entry.value === "number"
                  ? Number(entry.value.toFixed(2))
                  : entry.value}
                {isPercentage ? "%" : ""}
              </span>
            </div>
          ))}
        </div>
      </div>
    );
  }
  return null;
};

const CustomizedAxisTick = ({ x, y, payload }) => {
  const value = payload.value;
  const parts = value.split(" (");
  const line1 = parts[0];
  const line2 = parts[1] ? `(${parts[1]}` : "";

  return (
    <g transform={`translate(${x},${y})`}>
      <text
        x={0}
        y={0}
        dy={16}
        textAnchor="middle"
        fill="var(--color-muted-foreground)"
        fontSize={11}
      >
        <tspan textAnchor="middle" x="0">
          {line1}
        </tspan>
        {line2 && (
          <tspan textAnchor="middle" x="0" dy="14">
            {line2}
          </tspan>
        )}
      </text>
    </g>
  );
};

const renderCustomBarLabel = (props) => {
  const { x, y, width, height, value } = props;
  if (height < 12 || value <= 0) return null;
  return (
    <text
      x={x + width / 2}
      y={y + height / 2}
      fill="#fff"
      textAnchor="middle"
      dominantBaseline="middle"
      fontSize={11}
    >
      {value}
    </text>
  );
};

const EmptyChartState = ({
  iconName = "analytics",
  message = "No compliance data available",
}) => (
  <div className="flex flex-col items-center justify-center h-full text-center text-muted-foreground p-8 min-h-62.5">
    <Icon name={iconName} size={32} className="mb-3 opacity-50" />
    <p className="text-xs">{message}</p>
  </div>
);

export default function DeploymentComplianceCharts({
  showLink = false,
  startDate,
  endDate,
  frameworkFilter = "All",
  resultId,
  runHistory = null,
}) {
  const {
    dashboardData: data = [],
    loading,
    error,
  } = useDashboardAnalytics(
    "deployment-compliance-charts",
    getDeploymentComplianceChartsData,
    { startDate, endDate, frameworkFilter, resultId },
    { fallbackMessage: "Failed to fetch compliance charts data." }
  );
  const { dashboardData: fetchedRunHistory } = useDashboardAnalytics(
    "deployment-compliance-charts-history",
    getComplianceRunHistory,
    { startDate, endDate },
    {
      enabled: runHistory === null,
      fallbackMessage: "Failed to fetch compliance run history.",
    }
  );
  let effectiveRunHistory = [];
  if (Array.isArray(runHistory)) {
    effectiveRunHistory = runHistory;
  } else if (Array.isArray(fetchedRunHistory)) {
    effectiveRunHistory = fetchedRunHistory;
  }

  if (loading) {
    return (
      <CardWrapper left={<Skeleton className="h-5 w-48" />}>
        <div className="grid grid-cols-1 divide-y divide-border lg:grid-cols-3 lg:divide-x lg:divide-y-0">
          {[1, 2, 3].map((i) => (
            <div
              key={`compliance-chart-skeleton-${i}`}
              className="flex flex-col p-4 min-h-62.5"
            >
              <Skeleton className="h-4 w-36 mb-3" />
              <div className="flex-1 flex items-center justify-center">
                {i === 1 ? (
                  <Skeleton className="h-48 w-48 rounded-full" />
                ) : (
                  <Skeleton className="h-full w-full rounded" />
                )}
              </div>
            </div>
          ))}
        </div>
      </CardWrapper>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center p-8 text-center min-h-62.5 bg-card rounded border border-destructive/20 text-destructive col-span-full">
        <Icon name="warning" size={32} className="mb-3 opacity-80" />
        <h3 className="font-semibold text-sm">Failed to load charts</h3>
        <p className="text-xs opacity-80 mt-1">{error}</p>
      </div>
    );
  }

  // Derived Data for Pie Chart
  const totalCompliant = data.reduce((sum, item) => sum + item.compliant, 0);
  const totalNonCompliant = data.reduce(
    (sum, item) => sum + item.nonCompliant,
    0
  );
  const totalNotAssessed = data.reduce(
    (sum, item) => sum + (item.notAssessed || 0),
    0
  );
  const totalDps = data.reduce((sum, item) => sum + (item.totalDps || 0), 0);
  const totalOther =
    totalDps - (totalCompliant + totalNonCompliant + totalNotAssessed);
  const totalOverall =
    totalDps > 0
      ? totalDps
      : totalCompliant + totalNonCompliant + totalNotAssessed;

  const isEmpty = !data || data.length === 0 || totalOverall === 0;

  const OVERALL_DATA = [
    {
      name: LABELS[STATUS_COMPLIANT],
      value: totalCompliant,
      color: "var(--color-primary)",
    },
    {
      name: LABELS[STATUS_NOT_COMPLIANT],
      value: totalNonCompliant,
      color: "var(--color-destructive)",
    },
    {
      name: LABELS[STATUS_NOT_ASSESSED],
      value: totalNotAssessed,
      color: "#6b7280",
    },
  ];
  if (totalOther > 0) {
    OVERALL_DATA.push({
      name: "Other",
      value: totalOther,
      color: "var(--color-muted-foreground)",
    });
  }

  const BAR_DATA = data.map((item) => ({
    ...item,
    displayVersion: item.packageVersion
      ? `${item.frameworkVersion} \n (v${item.packageVersion})`
      : item.frameworkVersion,
  }));
  const activeRun = resultId
    ? effectiveRunHistory.find((run) => run.resultId === resultId)
    : null;
  const filteredTrendRuns = effectiveRunHistory.filter((run) => {
    if (frameworkFilter && frameworkFilter !== "All") {
      return [
        `${run.frameworkName} - ${run.packageVersion}`,
        `${run.frameworkName} - ${run.frameworkVersion} - ${run.packageVersion}`,
      ].includes(frameworkFilter);
    }
    if (activeRun?.deploymentFrameworkId) {
      return run.deploymentFrameworkId === activeRun.deploymentFrameworkId;
    }
    return true;
  });
  const TREND_DATA = (() => {
    if (
      (!frameworkFilter || frameworkFilter === "All") &&
      !activeRun?.deploymentFrameworkId
    ) {
      const byDay = new Map();
      for (const run of filteredTrendRuns) {
        const dayKey = String(run.createdAt || "").slice(0, 10);
        if (!dayKey) continue;
        const prev = byDay.get(dayKey) || {
          createdAt: run.createdAt,
          compliantCount: 0,
          totalDeploymentPoints: 0,
        };
        prev.compliantCount += Number(run.compliantCount || 0);
        prev.totalDeploymentPoints += Number(run.totalDeploymentPoints || 0);
        if (String(run.createdAt) > String(prev.createdAt)) {
          prev.createdAt = run.createdAt;
        }
        byDay.set(dayKey, prev);
      }
      return Array.from(byDay.values())
        .map((day) => ({
          ...day,
          compliancePercentage: day.totalDeploymentPoints
            ? Number(
                (
                  (day.compliantCount / day.totalDeploymentPoints) *
                  100
                ).toFixed(2)
              )
            : 0,
        }))
        .sort((first, second) =>
          first.createdAt.localeCompare(second.createdAt)
        );
    }
    return [...filteredTrendRuns]
      .map((run) => ({
        ...run,
        compliancePercentage: Number(
          Number(run.compliancePercentage ?? 0).toFixed(2)
        ),
      }))
      .sort((first, second) => first.createdAt.localeCompare(second.createdAt));
  })();

  return (
    <CardWrapper
      left="Deployment Compliance"
      right={
        showLink && (
          <Link
            to={ROUTES.compliance.deployment}
            className="text-primary flex items-center gap-1 text-xs hover:underline"
          >
            View All <Icon name="chevron-right" size="14px" />
          </Link>
        )
      }
    >
      <div className="grid grid-cols-1 divide-y divide-border lg:grid-cols-2 lg:divide-x lg:divide-y-0 -m-2 xl:grid-cols-4">
        {/* Overall Compliance Pie Chart */}
        <div className="flex flex-col px-4 py-3">
          <p className="mb-2 text-xs font-semibold text-foreground">
            Overall Compliance
          </p>
          <div className="flex-1 min-h-62.5">
            {isEmpty ? (
              <EmptyChartState
                iconName="analytics"
                message="No overall compliance data"
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={OVERALL_DATA}
                    cx="50%"
                    cy="50%"
                    innerRadius={70}
                    outerRadius={95}
                    paddingAngle={4}
                    dataKey="value"
                    stroke="none"
                    cornerRadius={6}
                  >
                    {OVERALL_DATA.map((entry, index) => (
                      <Cell key={`${entry.name}-${index}`} fill={entry.color} />
                    ))}
                    <Label
                      value={totalOverall}
                      position="center"
                      className="fill-foreground font-bold"
                      fontSize={24}
                      style={{ fill: "var(--color-foreground)" }}
                    />
                    <Label
                      value="Total"
                      position="center"
                      dy={20}
                      className="fill-muted-foreground font-medium"
                      fontSize={12}
                      style={{ fill: "var(--color-muted-foreground)" }}
                    />
                  </Pie>
                  <Tooltip content={<CustomTooltip />} />
                  <Legend
                    verticalAlign="bottom"
                    height={36}
                    iconType="circle"
                    wrapperStyle={{ fontSize: "12px" }}
                  />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Framework-wise Bar Chart */}
        <div className="flex flex-col px-4 py-3">
          <p className="mb-2 text-xs font-semibold text-foreground">
            Framework Performance
          </p>
          <div className="flex-1 min-h-62.5">
            {isEmpty ? (
              <EmptyChartState
                iconName="analytics"
                message="No framework performance data"
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={BAR_DATA}
                  margin={{ top: 10, right: 10, left: -30, bottom: 0 }}
                  barSize={32}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke="var(--color-border)"
                  />
                  <XAxis
                    dataKey="displayVersion"
                    interval={0}
                    tick={<CustomizedAxisTick />}
                    axisLine={false}
                    tickLine={false}
                    height={45}
                  />
                  <YAxis
                    tick={{
                      fontSize: 11,
                      fill: "var(--color-muted-foreground)",
                    }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: "var(--color-muted)", opacity: 0.2 }}
                    content={<CustomTooltip />}
                  />
                  <Legend
                    iconType="circle"
                    wrapperStyle={{ fontSize: "12px" }}
                  />
                  <Bar
                    dataKey={STATUS_COMPLIANT}
                    stackId="a"
                    fill="var(--color-primary)"
                    name={LABELS[STATUS_COMPLIANT]}
                    radius={[0, 0, 4, 4]}
                  >
                    <LabelList
                      dataKey={STATUS_COMPLIANT}
                      content={renderCustomBarLabel}
                    />
                  </Bar>
                  <Bar
                    dataKey={STATUS_NOT_COMPLIANT}
                    stackId="a"
                    fill="var(--color-destructive)"
                    name={LABELS[STATUS_NOT_COMPLIANT]}
                  >
                    <LabelList
                      dataKey={STATUS_NOT_COMPLIANT}
                      content={renderCustomBarLabel}
                    />
                  </Bar>
                  <Bar
                    dataKey={STATUS_NOT_ASSESSED}
                    stackId="a"
                    fill="#6b7280"
                    name={LABELS[STATUS_NOT_ASSESSED]}
                    radius={[4, 4, 0, 0]}
                  >
                    <LabelList
                      dataKey={STATUS_NOT_ASSESSED}
                      content={renderCustomBarLabel}
                    />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Compliance Score Bar Chart */}
        <div className="flex flex-col px-4 py-3">
          <p className="mb-2 text-xs font-semibold text-foreground">
            Compliance Score
          </p>
          <div className="flex-1 min-h-62.5">
            {isEmpty ? (
              <EmptyChartState
                iconName="bar-chart"
                message="No score data available"
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={BAR_DATA}
                  margin={{ top: 10, right: 10, left: -30, bottom: 0 }}
                  barSize={32}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke="var(--color-border)"
                  />
                  <XAxis
                    dataKey="displayVersion"
                    interval={0}
                    tick={<CustomizedAxisTick />}
                    axisLine={false}
                    tickLine={false}
                    height={45}
                  />
                  <YAxis
                    domain={[0, 100]}
                    tick={{
                      fontSize: 11,
                      fill: "var(--color-muted-foreground)",
                    }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: "var(--color-muted)", opacity: 0.2 }}
                    content={<CustomTooltip isPercentage />}
                  />
                  <Legend
                    iconType="circle"
                    wrapperStyle={{ fontSize: "12px" }}
                  />
                  <Bar
                    dataKey="score"
                    fill="var(--color-primary)"
                    name="Compliance Score (%)"
                    radius={[4, 4, 0, 0]}
                  >
                    <LabelList dataKey="score" content={renderCustomBarLabel} />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Historical Run Trend */}
        <div className="flex flex-col px-4 py-3">
          <p className="mb-2 text-xs font-semibold text-foreground">
            Historical Compliance Trend
          </p>
          <div className="flex-1 min-h-62.5">
            {TREND_DATA.length === 0 ? (
              <EmptyChartState message="No completed runs in this date range" />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={TREND_DATA}
                  margin={{ top: 10, right: 12, left: -20, bottom: 8 }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke="var(--color-border)"
                  />
                  <XAxis
                    dataKey="createdAt"
                    tickFormatter={(value) =>
                      new Date(value).toLocaleDateString()
                    }
                    tick={{
                      fontSize: 10,
                      fill: "var(--color-muted-foreground)",
                    }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    domain={[0, 100]}
                    tick={{
                      fontSize: 10,
                      fill: "var(--color-muted-foreground)",
                    }}
                  />
                  <Tooltip content={<CustomTooltip isPercentage />} />
                  <Line
                    type="monotone"
                    dataKey="compliancePercentage"
                    name="Compliance (%)"
                    stroke="var(--color-primary)"
                    strokeWidth={2}
                    dot={{ r: 3 }}
                    activeDot={{ r: 5 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>
    </CardWrapper>
  );
}
