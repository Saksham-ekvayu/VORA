/* eslint-disable react/prop-types */

import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Tooltip,
  Sector,
} from "recharts";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import useDeploymentFrameworkRoutes from "@/hooks/useDeploymentFrameworkRoutes";

// Custom tooltip component
const CustomTooltip = ({ active, payload, total }) => {
  if (active && payload?.length) {
    const item = payload[0].payload;
    const percentage = total > 0 ? ((item.value / total) * 100).toFixed(1) : 0;

    return (
      <div className="bg-background backdrop-blur-sm rounded px-4 py-2 shadow-xl border border-border z-100">
        <p className="text-sm font-semibold mb-1">{item.name}</p>
        <p className="text-xs">
          Points: <span className="font-medium">{item.value}</span>
        </p>
        <p className="text-xs">
          Percentage: <span className="font-medium">{percentage}%</span>
        </p>
      </div>
    );
  }
  return null;
};

export default function DeploymentPointsPieChart({ data }) {
  const [activeIndex, setActiveIndex] = useState(null);
  const navigate = useNavigate();
  const deploymentFrameworkRoutes = useDeploymentFrameworkRoutes();

  // data will look like: { name, value, color, id, packageVersion }
  const total = data.reduce((sum, d) => sum + d.value, 0);

  // Custom shape with hover effect - only pie expands
  const renderActiveShape = (props) => {
    const {
      cx,
      cy,
      innerRadius,
      outerRadius,
      startAngle,
      endAngle,
      fill,
      index,
      payload,
    } = props;

    const isActive = activeIndex === index;
    const radius = isActive ? outerRadius + 12 : outerRadius;
    const innerRad = isActive ? innerRadius - 4 : innerRadius;

    return (
      <g>
        <Sector
          cx={cx}
          cy={cy}
          innerRadius={innerRad}
          outerRadius={radius}
          startAngle={startAngle}
          endAngle={endAngle}
          fill={fill}
          stroke="#fff"
          strokeWidth={3}
          style={{
            transition: "all 0.3s ease-in-out",
            cursor: "pointer",
            filter: isActive
              ? "drop-shadow(0 4px 8px rgba(0,0,0,0.2))"
              : "none",
          }}
          onClick={() => {
            void navigate(
              deploymentFrameworkRoutes.packageAnalysis(payload.id, {
                "package-version": payload.packageVersion,
                tab: "controls",
              })
            );
          }}
        />
      </g>
    );
  };

  if (!data || data.length === 0) {
    return (
      <div className="w-full h-full flex items-center justify-center text-sm text-muted-foreground">
        No deployment points found
      </div>
    );
  }

  return (
    <div className="w-full h-full flex flex-row items-center gap-4 py-2">
      {/* Chart area */}
      <div className="w-1/2 relative h-full min-h-65">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              cx="50%"
              cy="50%"
              innerRadius={50}
              outerRadius={75}
              paddingAngle={4}
              dataKey="value"
              animationDuration={1000}
              animationBegin={0}
              animationEasing="ease-out"
              stroke="#fff"
              strokeWidth={3}
              isAnimationActive={true}
              activeIndex={activeIndex}
              activeShape={renderActiveShape}
              onMouseEnter={(_, index) => setActiveIndex(index)}
              onMouseLeave={() => setActiveIndex(null)}
            >
              {data.map((entry) => (
                <Cell
                  key={`cell-${entry.color}`}
                  fill={entry.color}
                  className="cursor-pointer transition-all duration-300"
                />
              ))}
            </Pie>
            <Tooltip
              content={<CustomTooltip total={total} />}
              wrapperStyle={{ zIndex: 1000 }}
            />
          </PieChart>
        </ResponsiveContainer>

        {/* Center content */}
        <div
          className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none"
          style={{ zIndex: 1 }}
        >
          <div className="text-2xl font-bold text-foreground">{total}</div>
          <div className="text-[10px] text-muted-foreground mt-0">
            Total Points
          </div>
        </div>
      </div>

      {/* Right legend with items and values - scrollable */}
      <div className="w-1/2 h-65 overflow-y-auto flex flex-col justify-center gap-2 pr-1 custom-scrollbar">
        {data.map((item) => (
          <button
            type="button"
            key={item.name}
            onClick={() =>
              void navigate(
                deploymentFrameworkRoutes.packageAnalysis(item.id, {
                  "package-version": item.packageVersion,
                  tab: "controls",
                })
              )
            }
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                void navigate(
                  deploymentFrameworkRoutes.packageAnalysis(item.id, {
                    "package-version": item.packageVersion,
                    tab: "controls",
                  })
                );
              }
            }}
            className="flex flex-col p-2 rounded bg-accent cursor-pointer hover:bg-accent/80 transition-colors text-left w-full border-0"
          >
            <div className="flex items-center gap-2 mb-1">
              <div
                className="w-2.5 h-2.5 rounded shrink-0"
                style={{ backgroundColor: item.color }}
              />
              <span
                className="text-[11px] font-medium text-foreground line-clamp-1"
                title={item.name}
              >
                {item.name}
              </span>
            </div>
            <div className="flex items-center justify-between pl-4.5">
              <span className="text-[11px] font-semibold text-foreground">
                {item.value} Points
              </span>
              <span className="text-[10px] text-muted-foreground">
                ({total > 0 ? ((item.value / total) * 100).toFixed(0) : 0}%)
              </span>
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}
