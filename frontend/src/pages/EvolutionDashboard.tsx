import { useState } from 'react';
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import { Play, Loader2 } from 'lucide-react';
import {
  useEvolutionMetrics,
  useEvolutionStatus,
  useSkills,
  usePromptVersions,
  useStartEvolution,
} from '../hooks/useEvolution';
import { format } from 'date-fns';

export default function EvolutionDashboard() {
  const [queries, setQueries] = useState('');
  const [maxCycles, setMaxCycles] = useState(5);

  const { data: metrics } = useEvolutionMetrics();
  const { data: status } = useEvolutionStatus();
  const { data: skills } = useSkills();
  const { data: promptVersions } = usePromptVersions();
  const startMutation = useStartEvolution();

  const handleStart = () => {
    const queryList = queries
      .split('\n')
      .map((q) => q.trim())
      .filter(Boolean);
    if (queryList.length === 0) return;
    startMutation.mutate({ queries: queryList, maxCycles });
  };

  const scoreData = metrics?.map((m) => ({
    cycle: `Cycle ${m.cycle}`,
    avg_score: Number((m.avg_score * 100).toFixed(1)),
  })) ?? [];

  const skillsData = metrics?.map((m) => ({
    cycle: `Cycle ${m.cycle}`,
    skills: m.skills_learned,
  })) ?? [];

  return (
    <div className="space-y-6">
      {/* Status indicator */}
      <div className="bg-white rounded-xl border border-gray-200 p-5">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-gray-800">
              Evolution Status
            </h3>
            <div className="flex items-center gap-2 mt-1">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  status?.running ? 'bg-green-500 animate-pulse' : 'bg-gray-300'
                }`}
              />
              <span className="text-sm text-gray-600">
                {status?.running
                  ? `Running - Cycle ${status.current_cycle} of ${status.total_cycles}`
                  : 'Idle'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Start evolution */}
      <div className="bg-white rounded-xl border border-gray-200 p-5">
        <h3 className="text-sm font-semibold text-gray-800 mb-3">
          Start Evolution
        </h3>
        <div className="space-y-3">
          <div>
            <label className="block text-sm text-gray-600 mb-1">
              Test Queries (one per line)
            </label>
            <textarea
              value={queries}
              onChange={(e) => setQueries(e.target.value)}
              placeholder="What are the key financial metrics?&#10;Summarize the investment thesis&#10;What are the risk factors?"
              rows={4}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div className="flex items-center gap-4">
            <div>
              <label className="block text-sm text-gray-600 mb-1">
                Max Cycles
              </label>
              <input
                type="number"
                value={maxCycles}
                onChange={(e) => setMaxCycles(Number(e.target.value))}
                min={1}
                max={50}
                className="w-24 px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div className="pt-5">
              <button
                onClick={handleStart}
                disabled={!queries.trim() || startMutation.isPending || status?.running}
                className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
              >
                {startMutation.isPending ? (
                  <Loader2 size={16} className="animate-spin" />
                ) : (
                  <Play size={16} />
                )}
                Start Evolution
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <h3 className="text-sm font-semibold text-gray-800 mb-4">
            Average Score Over Cycles
          </h3>
          {scoreData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <LineChart data={scoreData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis dataKey="cycle" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} domain={[0, 100]} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="avg_score"
                  stroke="#3b82f6"
                  strokeWidth={2}
                  name="Avg Score (%)"
                  dot={{ fill: '#3b82f6', r: 4 }}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex items-center justify-center h-[250px]">
              <p className="text-sm text-gray-400">No data yet</p>
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <h3 className="text-sm font-semibold text-gray-800 mb-4">
            Skills Learned Per Cycle
          </h3>
          {skillsData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={skillsData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis dataKey="cycle" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar
                  dataKey="skills"
                  fill="#10b981"
                  name="Skills Learned"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex items-center justify-center h-[250px]">
              <p className="text-sm text-gray-400">No data yet</p>
            </div>
          )}
        </div>
      </div>

      {/* Skills table */}
      <div className="bg-white rounded-xl border border-gray-200 p-5">
        <h3 className="text-sm font-semibold text-gray-800 mb-4">
          Learned Skills
        </h3>
        {skills && skills.length > 0 ? (
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="text-left py-2 text-sm font-medium text-gray-600">
                  Name
                </th>
                <th className="text-left py-2 text-sm font-medium text-gray-600">
                  Description
                </th>
                <th className="text-left py-2 text-sm font-medium text-gray-600">
                  Category
                </th>
                <th className="text-left py-2 text-sm font-medium text-gray-600">
                  Score
                </th>
                <th className="text-left py-2 text-sm font-medium text-gray-600">
                  Uses
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {skills.map((skill) => (
                <tr key={skill.id}>
                  <td className="py-2 text-sm font-medium text-gray-800">
                    {skill.name}
                  </td>
                  <td className="py-2 text-sm text-gray-600">
                    {skill.description}
                  </td>
                  <td className="py-2">
                    <span className="text-xs bg-gray-100 text-gray-700 px-2 py-0.5 rounded-full">
                      {skill.category}
                    </span>
                  </td>
                  <td className="py-2 text-sm text-gray-700">
                    {(skill.score * 100).toFixed(0)}%
                  </td>
                  <td className="py-2 text-sm text-gray-700">
                    {skill.usage_count}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="text-sm text-gray-400 text-center py-6">
            No skills learned yet. Start an evolution cycle to begin learning.
          </p>
        )}
      </div>

      {/* Prompt versions */}
      <div className="bg-white rounded-xl border border-gray-200 p-5">
        <h3 className="text-sm font-semibold text-gray-800 mb-4">
          Prompt Version History
        </h3>
        {promptVersions && promptVersions.length > 0 ? (
          <div className="space-y-2">
            {promptVersions.map((pv) => (
              <div
                key={pv.id}
                className="flex items-center justify-between py-2 px-3 bg-gray-50 rounded-lg"
              >
                <div>
                  <span className="text-sm font-medium text-gray-800">
                    {pv.prompt_name}
                  </span>
                  <span className="text-xs text-gray-500 ml-2">
                    v{pv.version}
                  </span>
                </div>
                <div className="flex items-center gap-4">
                  <span className="text-sm text-gray-600">
                    Score: {(pv.score * 100).toFixed(0)}%
                  </span>
                  <span className="text-xs text-gray-400">
                    {format(new Date(pv.created_at), 'MMM d, yyyy')}
                  </span>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-gray-400 text-center py-6">
            No prompt versions yet.
          </p>
        )}
      </div>
    </div>
  );
}
