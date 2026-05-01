import { useEffect, useRef, useState } from 'react';
import { Play, Pause, FastForward, Upload, Settings, RefreshCw, TestTube } from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';

interface Agent {
  id: string;
  name: string;
  x: number;
  y: number;
  health: number;
  action: string;
  strategy?: string;
  calories_produced?: number;
  site_id?: string;
  site_name?: string;
  age?: number;
  life_stage?: string;
  caregiver_id?: string;
  inventory?: {
     periphyton: number;
     rock: number;
  }
}

interface Site {
  id: string;
  name: string;
  x: number;
  y: number;
  population: number;
  food_stores: number;
  agriculture_level: number;
  buildings: { huts: number; granary: number; temple: number; garden: number };
  trade_partners: string[];
}

interface GridCell {
  x: number;
  y: number;
  type: number;
  inundated: boolean;
  resources: { periphyton: number };
  fertility?: number;
}

interface Environment {
  season: 'wet' | 'dry';
  precipitation: number;
  cells: GridCell[];
  metrics?: {
    swidden_calories: number;
    periphyton_calories: number;
    swidden_population: number;
    periphyton_population: number;
    total_trade_events?: number;
    births?: number;
    deaths?: number;
  }
}

interface SimulationState {
  tick: number;
  agents: Agent[];
  sites: Site[];
  environment: Environment | null;
}

interface MetricHistoryPoint {
  tick: number;
  swiddenPop: number;
  periPop: number;
  swiddenCal: number;
  periCal: number;
}

function App() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [socket, setSocket] = useState<WebSocket | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [simState, setSimState] = useState<SimulationState>({
    tick: 0,
    agents: [],
    sites: [],
    environment: null,
  });
  
  const [sidebarTab, setSidebarTab] = useState<'agents' | 'sites' | 'hypothesis' | 'log'>('agents');
  const [metricsHistory, setMetricsHistory] = useState<MetricHistoryPoint[]>([]);

  // Init WebSocket Connection
  useEffect(() => {
    const ws = new WebSocket('ws://localhost:8888/ws');
    
    ws.onopen = () => {
      console.log('Connected to Concordia Backend');
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'state_update') {
        if (data.tick === 0) {
          setMetricsHistory([]); // Reset history on new epoch
        }
        
        setSimState({
          tick: data.tick,
          agents: data.agents,
          sites: data.sites || [],
          environment: data.environment
        });

        if (data.environment?.metrics) {
          setMetricsHistory(prev => [
            ...prev.slice(-49), // Keep last 50 data points max for chart
            {
              tick: data.tick,
              swiddenPop: data.environment.metrics.swidden_population,
              periPop: data.environment.metrics.periphyton_population,
              swiddenCal: data.environment.metrics.swidden_calories,
              periCal: data.environment.metrics.periphyton_calories
            }
          ]);
        }
      }
    };

    setSocket(ws);

    return () => {
      ws.close();
    };
  }, []);

  // Canvas Render Loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const GRID_SIZE = 20; // 20x20 grid
    const CELL_SIZE = 30; // 30px per cell
    canvas.width = GRID_SIZE * CELL_SIZE;
    canvas.height = GRID_SIZE * CELL_SIZE;

    // Clear canvas
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Draw Map / Environment Cells
    if (simState.environment && simState.environment.cells) {
       simState.environment.cells.forEach(cell => {
          const xPx = cell.x * CELL_SIZE;
          const yPx = cell.y * CELL_SIZE;
          
          if (cell.type === 1) { // Wetland
              // Base wetland color
              ctx.fillStyle = 'rgba(76, 175, 80, 0.4)'; 
              if (cell.inundated) {
                  // Inundated (wet season)
                  ctx.fillStyle = 'rgba(46, 125, 50, 0.8)'; 
              }
              ctx.fillRect(xPx, yPx, CELL_SIZE, CELL_SIZE);
              
              // Draw Periphyton if available
              if (cell.resources.periphyton > 0) {
                  ctx.fillStyle = 'rgba(205, 220, 57, 0.8)'; // algae green
                  ctx.beginPath();
                  ctx.arc(xPx + CELL_SIZE/2, yPx + CELL_SIZE/2, cell.resources.periphyton, 0, 2*Math.PI);
                  ctx.fill();
              }
          } else if (cell.type === 2) { // Cenote
              ctx.fillStyle = 'rgba(33, 150, 243, 0.9)'; // Deep water blue
              ctx.beginPath();
              ctx.arc(xPx + CELL_SIZE/2, yPx + CELL_SIZE/2, CELL_SIZE/2.5, 0, 2 * Math.PI);
              ctx.fill();
          } else {
              // Upland / Empty
              // Ensure we don't accidentally fill it with the last color used
              ctx.clearRect(xPx, yPx, CELL_SIZE, CELL_SIZE);
          }
       });
    }

    // Draw Grid Lines (subtle)
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.05)';
    ctx.lineWidth = 1;

    for (let i = 0; i <= GRID_SIZE; i++) {
        ctx.beginPath();
        ctx.moveTo(i * CELL_SIZE, 0);
        ctx.lineTo(i * CELL_SIZE, canvas.height);
        ctx.stroke();
        
        ctx.beginPath();
        ctx.moveTo(0, i * CELL_SIZE);
        ctx.lineTo(canvas.width, i * CELL_SIZE);
        ctx.stroke();
    }

    // === DRAW SETTLEMENTS ===
    const siteMap = new Map<string, Site>();
    simState.sites.forEach(site => {
      siteMap.set(site.id, site);
      const sx = site.x * CELL_SIZE;
      const sy = site.y * CELL_SIZE;

      // Settlement base marker (amber glow)
      ctx.fillStyle = 'rgba(251, 191, 36, 0.15)';
      ctx.beginPath();
      ctx.arc(sx + CELL_SIZE/2, sy + CELL_SIZE/2, CELL_SIZE * 1.2, 0, 2 * Math.PI);
      ctx.fill();

      // Draw buildings as small colored rectangles clustered around the site
      const b = site.buildings;
      const bSize = 5;
      let bi = 0;
      const drawBuilding = (color: string) => {
        const angle = (bi / 8) * Math.PI * 2;
        const dist = 8;
        const bx = sx + CELL_SIZE/2 + Math.cos(angle) * dist - bSize/2;
        const by = sy + CELL_SIZE/2 + Math.sin(angle) * dist - bSize/2;
        ctx.fillStyle = color;
        ctx.fillRect(bx, by, bSize, bSize);
        bi++;
      };
      for (let h = 0; h < b.huts; h++) drawBuilding('#d4a574'); // tan huts
      for (let g = 0; g < b.granary; g++) drawBuilding('#f59e0b'); // yellow granary
      for (let g = 0; g < b.garden; g++) drawBuilding('#22c55e'); // green gardens
      for (let t = 0; t < b.temple; t++) drawBuilding('#ef4444'); // red temple

      // Site name label
      ctx.font = 'bold 10px Inter';
      ctx.textAlign = 'center';
      const labelText = `${site.name} (${site.population})`;
      const tw = ctx.measureText(labelText).width;
      ctx.fillStyle = 'rgba(0,0,0,0.7)';
      ctx.fillRect(sx + CELL_SIZE/2 - tw/2 - 3, sy - 12, tw + 6, 13);
      ctx.fillStyle = '#fbbf24';
      ctx.fillText(labelText, sx + CELL_SIZE/2, sy - 2);
    });

    // === DRAW TRADE ROUTES ===
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = 'rgba(251, 191, 36, 0.5)';
    ctx.lineWidth = 1.5;
    simState.sites.forEach(site => {
      site.trade_partners.forEach(partnerId => {
        const partner = siteMap.get(partnerId);
        if (partner && site.id < partnerId) { // draw once per pair
          ctx.beginPath();
          ctx.moveTo(site.x * CELL_SIZE + CELL_SIZE/2, site.y * CELL_SIZE + CELL_SIZE/2);
          ctx.lineTo(partner.x * CELL_SIZE + CELL_SIZE/2, partner.y * CELL_SIZE + CELL_SIZE/2);
          ctx.stroke();
        }
      });
    });
    ctx.setLineDash([]);

    // === DRAW AGENTS ===
    simState.agents.forEach(agent => {
      const xPx = agent.x * CELL_SIZE + (CELL_SIZE / 2);
      const yPx = agent.y * CELL_SIZE + (CELL_SIZE / 2);

      ctx.beginPath();
      ctx.arc(xPx, yPx, 5, 0, 2 * Math.PI);
      ctx.fillStyle = agent.strategy === 'periphyton' ? '#60a5fa' : '#c084fc';
      ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.4)';
      ctx.lineWidth = 1;
      ctx.stroke();
      
      // Agent name
      ctx.font = '9px Inter';
      ctx.textAlign = 'center';
      ctx.fillStyle = '#ffffff';
      ctx.fillText(agent.name.split(' ')[0], xPx, yPx - 8);
      
      // Action text
      ctx.font = '8px Inter';
      ctx.fillStyle = '#94a3b8';
      ctx.fillText(agent.action, xPx, yPx + 14);
    });

  }, [simState]);


  const togglePlay = () => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      const command = !isPlaying ? 'start' : 'pause';
      socket.send(JSON.stringify({ type: 'command', action: command }));
      setIsPlaying(!isPlaying);
    }
  };

  const stepSimulation = () => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: 'command', action: 'step' }));
    }
  };

  const fileInputRef = useRef<HTMLInputElement>(null);

  const loadHypothesis = () => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      const parsedData = {
        "tick": 0,
        "environment": { "season": "wet", "precipitation": 100 },
        "agents": [
          { "id": "agent_swidden_1", "name": "Balam (Swidden)", "x": 3, "y": 3, "health": 100, "action": "farming", "inventory": { "periphyton": 0, "rock": 0 }, "strategy": "swidden", "calories_produced": 0, "plot_x": 3, "plot_y": 3 },
          { "id": "agent_swidden_2", "name": "Ixchel (Swidden)", "x": 3, "y": 18, "health": 100, "action": "farming", "inventory": { "periphyton": 0, "rock": 0 }, "strategy": "swidden", "calories_produced": 0, "plot_x": 3, "plot_y": 18 },
          { "id": "agent_swidden_3", "name": "Kinich (Swidden)", "x": 18, "y": 3, "health": 100, "action": "farming", "inventory": { "periphyton": 0, "rock": 0 }, "strategy": "swidden", "calories_produced": 0, "plot_x": 18, "plot_y": 3 },
          { "id": "agent_peri_1", "name": "Zac (Periphyton)", "x": 8, "y": 12, "health": 100, "action": "farming", "inventory": { "periphyton": 5, "rock": 0 }, "strategy": "periphyton", "calories_produced": 0, "plot_x": 8, "plot_y": 12 },
          { "id": "agent_peri_2", "name": "Chaac (Periphyton)", "x": 12, "y": 8, "health": 100, "action": "farming", "inventory": { "periphyton": 5, "rock": 0 }, "strategy": "periphyton", "calories_produced": 0, "plot_x": 12, "plot_y": 8 },
          { "id": "agent_peri_3", "name": "Apuch (Periphyton)", "x": 14, "y": 16, "health": 100, "action": "farming", "inventory": { "periphyton": 5, "rock": 0 }, "strategy": "periphyton", "calories_produced": 0, "plot_x": 14, "plot_y": 16 }
        ]
      };
      socket.send(JSON.stringify({ type: 'command', action: 'load_config', data: parsedData }));
      console.log("Pre-loaded Fedick Hypothesis config.");
    }
  };

  const handleFileUpload = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (e) => {
      try {
        const content = e.target?.result as string;
        const parsedData = JSON.parse(content);
        if (socket && socket.readyState === WebSocket.OPEN) {
          socket.send(JSON.stringify({ type: 'command', action: 'load_config', data: parsedData }));
          console.log("Uploaded config to Concordia.", parsedData);
        }
      } catch (err) {
        console.error("Failed to parse JSON configuration file", err);
        alert("Invalid JSON file uploaded. Please upload a structured config.");
      }
    };
    reader.readAsText(file);
    if(fileInputRef.current) fileInputRef.current.value = '';
  };

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      return (
        <div style={{ background: 'rgba(22, 27, 34, 0.95)', border: '1px solid rgba(255,255,255,0.1)', padding: '10px', borderRadius: '4px', fontSize: '0.8rem' }}>
          <p style={{ color: '#fff', marginBottom: '4px' }}>Tick: {label}</p>
          {payload.map((entry: any, index: number) => (
            <p key={index} style={{ color: entry.color, margin: 0 }}>
              {entry.name}: {entry.value}
            </p>
          ))}
        </div>
      );
    }
    return null;
  };

  return (
    <div className="app-container">
      
      <div className="map-container">
        <div className="map-background"></div>
        <canvas ref={canvasRef} className="simulation-canvas"></canvas>

        <div className="map-legend">
          <h4 style={{ fontSize: '0.9rem', marginBottom: '4px', letterSpacing: '0.5px' }}>Grid Legend</h4>
          <div className="legend-item">
            <div className="legend-swatch" style={{ background: 'rgba(76, 175, 80, 0.4)' }}></div>
            <span>Wetland (Dry Season)</span>
          </div>
          <div className="legend-item">
            <div className="legend-swatch" style={{ background: 'rgba(46, 125, 50, 0.8)' }}></div>
            <span>Wetland (Inundated)</span>
          </div>
          <div className="legend-item">
            <div className="legend-swatch" style={{ background: 'rgba(33, 150, 243, 0.9)' }}></div>
            <span>Cenote (Water)</span>
          </div>
          <div className="legend-item">
            <div className="legend-swatch" style={{ background: 'rgba(205, 220, 57, 0.8)', borderRadius: '50%' }}></div>
            <span>Periphyton Bloom</span>
          </div>
          <div className="legend-item" style={{ marginTop: '4px' }}>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>* Clear cells are Upland Forest</span>
          </div>
        </div>
      </div>

      <div className="ui-overlay">
        
        <header className="glass-panel header-panel">
          <div className="header-titles">
            <h1>🏛️ Yalahau Region Simulator</h1>
            <p>🌿 Concordia Agent-Based Maya Survival Model</p>
          </div>
          
          <div className="controls-group">
            <button className="btn" onClick={loadHypothesis} style={{ backgroundColor: '#238636', borderColor: '#238636', color: 'white' }}>
              <TestTube size={16} /> Load Fedick Hypothesis
            </button>
            <input 
              type="file" 
              accept=".json" 
              style={{ display: 'none' }} 
              ref={fileInputRef} 
              onChange={handleFileUpload}
            />
            <button className="btn" onClick={() => fileInputRef.current?.click()}>
              <Upload size={16} /> Data Upload
            </button>
            <button className="btn" onClick={() => {}}>
              <Settings size={16} /> Config
            </button>
          </div>
        </header>

        <aside className="glass-panel sidebar-right">
          <div className="controls-group" style={{ marginBottom: '16px', justifyContent: 'center' }}>
            <button className={`btn ${isPlaying ? '' : 'primary'}`} onClick={togglePlay}>
              {isPlaying ? <Pause size={18} /> : <Play size={18} />}
              {isPlaying ? 'Pause' : 'Start'}
            </button>
            <button className="btn" onClick={stepSimulation} disabled={isPlaying}>
              <FastForward size={18} /> Step
            </button>
            <button className="btn">
              <RefreshCw size={18} />
            </button>
          </div>

          <div className="status-bar">
            <div className={`status-dot ${isPlaying ? 'running' : 'completed'}`} />
            <span className="status-text">{isPlaying ? 'Running' : 'Paused'}</span>
            <span className="sim-id">Tick: {simState.tick}</span>
          </div>

          <h3 className="section-label">📊 Simulation State</h3>
          
          <div className="stat-row">
            <span className="stat-label">👣 Step / Tick</span>
            <span className="stat-value">{simState.tick}</span>
          </div>
          
          <div className="stat-row">
            <span className="stat-label">🌦️ Season</span>
            <span className="stat-value" style={{ textTransform: 'capitalize', color: simState.environment?.season === 'wet' ? '#2f81f7' : '#d29922' }}>
              {simState.environment?.season || 'Loading...'}
            </span>
          </div>

          <div className="stat-row">
            <span className="stat-label">👥 People</span>
            <span className="stat-value">{simState.agents.filter(a => a.health > 0).length}</span>
          </div>
          <div className="stat-row">
            <span className="stat-label">👶 Births</span>
            <span className="stat-value" style={{ color: '#34d399' }}>{simState.environment?.metrics?.births || 0}</span>
          </div>
          <div className="stat-row">
            <span className="stat-label">💀 Deaths</span>
            <span className="stat-value" style={{ color: '#f87171' }}>{simState.environment?.metrics?.deaths || 0}</span>
          </div>
          
          <div className="stat-row">
            <span className="stat-label">💧 Rain Total</span>
            <span className="stat-value">{simState.environment?.precipitation || 0}mm</span>
          </div>

          <hr className="divider" />

          {/* TAB SWITCHER */}
          <div className="sidebar-tabs">
            <button 
              className={`sidebar-tab ${sidebarTab === 'agents' ? 'active' : ''}`}
              onClick={() => setSidebarTab('agents')}
            >
              👥 Agents
            </button>
            <button 
              className={`sidebar-tab ${sidebarTab === 'sites' ? 'active' : ''}`}
              onClick={() => setSidebarTab('sites')}
            >
              🏘️ Sites
            </button>
            <button 
              className={`sidebar-tab ${sidebarTab === 'hypothesis' ? 'active' : ''}`}
              onClick={() => setSidebarTab('hypothesis')}
            >
              🧪 Hyp
            </button>
            <button 
              className={`sidebar-tab ${sidebarTab === 'log' ? 'active' : ''}`}
              onClick={() => setSidebarTab('log')}
            >
              📜 Log
            </button>
          </div>

          {/* TAB CONTENT */}
          <div className="sidebar-tab-content">
          
            {sidebarTab === 'hypothesis' && simState.environment?.metrics && (
              <div style={{ padding: '8px 0' }}>
                <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', marginBottom: '12px' }}>
                  Comparing Traditional Swidden vs Periphyton Fertilization strategy efficiency over time.
                </p>
                
                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  {/* Swidden Stats */}
                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', marginBottom: '4px' }}>
                      <span style={{ color: '#d2a8ff' }}>Traditional Swidden</span>
                      <span>Pop: {simState.environment.metrics.swidden_population}</span>
                    </div>
                    <div className="progress-bar-bg" title="Calories">
                      <div className="progress-bar-fill" style={{ width: `${Math.min(100, (simState.environment.metrics.swidden_calories / 500) * 100)}%`, backgroundColor: '#d2a8ff' }}></div>
                    </div>
                    <div style={{ fontSize: '0.7rem', color: '#8b949e', textAlign: 'right', marginTop: '2px' }}>{simState.environment.metrics.swidden_calories} cal</div>
                  </div>

                  {/* Periphyton Stats */}
                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', marginBottom: '4px' }}>
                      <span style={{ color: '#a5d6ff' }}>Periphyton Fertilizer</span>
                      <span>Pop: {simState.environment.metrics.periphyton_population}</span>
                    </div>
                    <div className="progress-bar-bg" title="Calories">
                      <div className="progress-bar-fill" style={{ width: `${Math.min(100, (simState.environment.metrics.periphyton_calories / 500) * 100)}%`, backgroundColor: '#a5d6ff' }}></div>
                    </div>
                    <div style={{ fontSize: '0.7rem', color: '#8b949e', textAlign: 'right', marginTop: '2px' }}>{simState.environment.metrics.periphyton_calories} cal</div>
                  </div>
                </div>
              </div>
            )}

            {sidebarTab === 'agents' && (() => {
              const stageEmoji: Record<string, string> = {
                infant: '👶', child: '🧒', adolescent: '🧑', adult: '🧑‍🌾', elder: '🧓'
              };
              const stageColor: Record<string, string> = {
                infant: '#f9a8d4', child: '#fde68a', adolescent: '#6ee7b7', adult: '#a5d6ff', elder: '#d2a8ff'
              };
              return (
                <div className="agent-list">
                  {simState.agents.map(agent => {
                    const stage = agent.life_stage || 'adult';
                    const emoji = stageEmoji[stage] || '🧑‍🌾';
                    const color = stageColor[stage] || '#a5d6ff';
                    return (
                      <div key={agent.id} className="agent-item" style={{ opacity: agent.health > 0 ? 1 : 0.5, borderLeft: `2px solid ${color}` }}>
                        <div className="agent-header">
                          <span className="agent-name" style={{ color }}>
                            {emoji} {agent.name}
                          </span>
                          <span className="agent-action" style={{ fontSize: '0.7rem' }}>{agent.action}</span>
                        </div>

                        <div style={{ display: 'flex', gap: '8px', fontSize: '0.7rem', color: 'var(--text-secondary)', marginTop: '2px', flexWrap: 'wrap' }}>
                          <span>{stage} · age {agent.age ?? '?'}</span>
                          {agent.site_name && <span>📍 {agent.site_name}</span>}
                          {stage === 'infant' && agent.caregiver_id && <span>♥ cared for</span>}
                          {(stage === 'adult' || stage === 'adolescent') && (
                            <>
                              <span>🌿 {agent.inventory?.periphyton || 0}</span>
                              <span>🔥 {agent.calories_produced || 0} cal</span>
                            </>
                          )}
                        </div>

                        <div className="progress-bar-bg" title={`Health: ${agent.health}%`}>
                          <div
                            className="progress-bar-fill"
                            style={{ width: `${agent.health}%`, backgroundColor: agent.health > 50 ? '#3fb950' : '#f85149' }}
                          ></div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              );
            })()}

            {sidebarTab === 'sites' && (
              <div className="agent-list">
                {simState.sites.map(site => (
                  <div key={site.id} className="agent-item">
                    <div className="agent-header">
                      <span className="agent-name" style={{ color: '#fbbf24' }}>{site.name}</span>
                      <span className="agent-action">Pop: {site.population}</span>
                    </div>
                    <div style={{ display: 'flex', gap: '8px', fontSize: '0.7rem', color: 'var(--text-secondary)', marginTop: '2px', flexWrap: 'wrap' }}>
                      <span>🍞 {Math.round(site.food_stores)}kg</span>
                      <span>🌾 Ag: {site.agriculture_level}%</span>
                      <span>🏠 {site.buildings.huts}</span>
                      <span>🌿 {site.buildings.garden}</span>
                      {site.buildings.granary > 0 && <span>🏪 Granary</span>}
                      {site.buildings.temple > 0 && <span>🏛️ Temple</span>}
                    </div>
                    {site.trade_partners.length > 0 && (
                      <div style={{ fontSize: '0.65rem', color: '#fbbf24', marginTop: '4px' }}>
                        📦 Trading with {site.trade_partners.length} site(s)
                      </div>
                    )}
                    <div className="progress-bar-bg" title={`Food: ${Math.round(site.food_stores)}`}>
                      <div className="progress-bar-fill" style={{ width: `${Math.min(100, site.food_stores)}%`, backgroundColor: site.food_stores > 50 ? '#22c55e' : '#f59e0b' }}></div>
                    </div>
                  </div>
                ))}
              </div>
            )}
            
            {sidebarTab === 'log' && (
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                System events and agent logs will appear here when connected to the LLM backend.
              </div>
            )}
            
          </div>
        </aside>

        {/* BOTTOM CHARTS PANEL */}
        <div className="bottom-charts">
          <div className="glass-panel charts-row">
            <div className="chart-cell">
              <h2>🌿 Strategy Caloric Output</h2>
              <div style={{ height: '160px', width: '100%' }}>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={metricsHistory} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                    <XAxis dataKey="tick" stroke="rgba(255,255,255,0.2)" tick={{ fill: '#7d8590', fontSize: 10 }} />
                    <YAxis stroke="rgba(255,255,255,0.2)" tick={{ fill: '#7d8590', fontSize: 10 }} />
                    <Tooltip content={<CustomTooltip />} />
                    <Line type="monotone" dataKey="swiddenCal" name="Swidden Calories" stroke="#d2a8ff" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="periCal" name="Periphyton Calories" stroke="#a5d6ff" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
            
            <div className="chart-cell">
              <h2>👥 Population Survival</h2>
              <div style={{ height: '160px', width: '100%' }}>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={metricsHistory} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                    <XAxis dataKey="tick" stroke="rgba(255,255,255,0.2)" tick={{ fill: '#7d8590', fontSize: 10 }} />
                    <YAxis stroke="rgba(255,255,255,0.2)" tick={{ fill: '#7d8590', fontSize: 10 }} />
                    <Tooltip content={<CustomTooltip />} />
                    <Line type="stepAfter" dataKey="swiddenPop" name="Swidden Demographics" stroke="#d2a8ff" strokeWidth={2} dot={false} />
                    <Line type="stepAfter" dataKey="periPop" name="Periphyton Demographics" stroke="#a5d6ff" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}

export default App;
