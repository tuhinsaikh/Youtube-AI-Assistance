import React, { useState, useEffect } from 'react';

const API_BASE = 'http://localhost:8000/api';

// Helper to parse the raw script string into structured fields
function parseScript(scriptStr) {
  if (!scriptStr) {
    return { title: '', style: '', tone: '', scenes: [] };
  }

  // Extract title, style/category, tone
  const titleMatch = scriptStr.match(/ভিডিওর শিরোনাম:\s*(.*?)(?=\n|$)/i);
  const styleMatch = scriptStr.match(/ধরণ:\s*(.*?)(?=\n|$)/i);
  const toneMatch = scriptStr.match(/টোন:\s*(.*?)(?=\n|$)/i);

  const title = titleMatch ? titleMatch[1].trim() : '';
  const style = styleMatch ? styleMatch[1].trim() : '';
  const tone = toneMatch ? toneMatch[1].trim() : '';

  // Extract scenes
  // A scene block starts with a timestamp in square brackets, e.g. [০:০০ - ০:১০] or [0:00 - 0:10]
  const sceneRegex = /\[([0-9০-৯]+:[0-9০-৯]+|[0-9০-৯]+)\s*-\s*([0-9০-৯]+:[0-9০-৯]+|[0-9০-৯]+)\]/g;
  const scenes = [];
  
  let match;
  const matches = [];
  while ((match = sceneRegex.exec(scriptStr)) !== null) {
    matches.push({
      timestamp: match[0],
      index: match.index,
      length: match[0].length
    });
  }

  for (let i = 0; i < matches.length; i++) {
    const current = matches[i];
    const next = matches[i + 1];
    const startIndex = current.index + current.length;
    const endIndex = next ? next.index : scriptStr.length;
    const content = scriptStr.substring(startIndex, endIndex).trim();

    const sectionMatch = content.match(/সেকশন:\s*(.*?)(?=\n\s*(?:ভিজুয়াল|ব্যাকগ্রাউন্ড\s*মিউজিক|ভয়েস-ওভার|$))/i);
    const visualMatch = content.match(/ভিজুয়াল:\s*(.*?)(?=\n\s*(?:সেকশন|ব্যাকগ্রাউন্ড\s*মিউজিক|ভয়েস-ওভার|$))/i);
    const musicMatch = content.match(/ব্যাকগ্রাউন্ড\s*মিউজিক:\s*(.*?)(?=\n\s*(?:সেকশন|ভিজুয়াল|ভয়েস-ওভার|$))/i);
    const voiceMatch = content.match(/ভয়েস-ওভার:\s*(.*?)(?=\n\s*(?:সেকশন|ভিজুয়াল|ব্যাকগ্রাউন্ড\s*মিউজিক|$))/i);

    scenes.push({
      timestamp: current.timestamp,
      section: sectionMatch ? sectionMatch[1].trim() : '',
      visual: visualMatch ? visualMatch[1].trim() : '',
      bg_music: musicMatch ? musicMatch[1].trim() : '',
      voice_over: voiceMatch ? voiceMatch[1].trim() : ''
    });
  }

  return { title, style, tone, scenes };
}

// Helper to serialize parsed script object back to raw string format
function serializeScript(parsed) {
  let lines = [];
  lines.push(`ভিডিওর শিরোনাম: ${parsed.title}`);
  lines.push(`ধরণ: ${parsed.style}`);
  lines.push(`টোন: ${parsed.tone}`);
  lines.push('');
  
  parsed.scenes.forEach(scene => {
    lines.push(scene.timestamp);
    lines.push(`সেকশন: ${scene.section}`);
    lines.push(`ভিজুয়াল: ${scene.visual}`);
    lines.push(`ব্যাকগ্রাউন্ড মিউজিক: ${scene.bg_music}`);
    lines.push(`ভয়েস-ওভার: ${scene.voice_over}`);
    lines.push('');
  });
  
  return lines.join('\n').trim();
}

function App() {
  const [currentStage, setCurrentStage] = useState(0); // 0: Topics, 1: Script, 2: Scenes
  const [model, setModel] = useState('llama3:latest');
  const [models, setModels] = useState(['llama3:latest', 'gemma3:latest']);
  const [isMocked, setIsMocked] = useState(true);
  
  const [allTopics, setAllTopics] = useState([]);
  const [currentPage, setCurrentPage] = useState(0);
  const [selectedTopic, setSelectedTopic] = useState(null);
  
  const [script, setScript] = useState('');
  const [parsedScript, setParsedScript] = useState({ title: '', style: '', tone: '', scenes: [] });
  const [refineFeedback, setRefineFeedback] = useState('');
  
  const [scenes, setScenes] = useState([]);
  const [scenesTab, setScenesTab] = useState('storyboard'); // 'storyboard' or 'folder-checklist'
  const [completedAssets, setCompletedAssets] = useState({});

  useEffect(() => {
    if (script) {
      setParsedScript(parseScript(script));
    }
  }, [script]);

  const handleUpdateHeader = (field, value) => {
    const updated = {
      ...parsedScript,
      [field]: value
    };
    setParsedScript(updated);
    setScript(serializeScript(updated));
  };

  const handleUpdateScene = (index, field, value) => {
    const updatedScenes = [...parsedScript.scenes];
    updatedScenes[index] = {
      ...updatedScenes[index],
      [field]: value
    };
    const updated = {
      ...parsedScript,
      scenes: updatedScenes
    };
    setParsedScript(updated);
    setScript(serializeScript(updated));
  };
  
  const [loading, setLoading] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState('');
  const [error, setError] = useState(null);
  const [copiedIndex, setCopiedIndex] = useState(null);

  // Fetch available models on load
  useEffect(() => {
    fetchModels();
  }, []);

  const fetchModels = async () => {
    try {
      const res = await fetch(`${API_BASE}/models`);
      const data = await res.json();
      if (data.models) {
        setModels(data.models);
        setIsMocked(data.mocked);
        if (data.models.length > 0 && !data.models.includes(model)) {
          setModel(data.models[0]);
        }
      }
    } catch (err) {
      console.error('Error fetching models:', err);
      setIsMocked(true);
    }
  };

  const handleFetchTrends = async () => {
    setLoading(true);
    setLoadingMessage('Subagent 1 collecting raw feeds & Subagent 2 filtering political topics...');
    setError(null);
    setSelectedTopic(null);
    setAllTopics([]);
    setCurrentPage(0);
    try {
      const res = await fetch(`${API_BASE}/trends/fetch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model }),
      });
      const data = await res.json();
      if (data.success) {
        setAllTopics(data.ranked_topics);
      } else {
        setError(data.detail || 'Failed to fetch trends');
      }
    } catch (err) {
      setError('Connection to backend failed. Make sure FastAPI server is running.');
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateScript = async (durationType = 'short') => {
    if (!selectedTopic) return;
    setLoading(true);
    setLoadingMessage('Writing Bengali script with hook, body, and CTA cues...');
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/script/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic: selectedTopic.title, model, duration_type: durationType }),
      });
      const data = await res.json();
      if (data.success) {
        setScript(data.script);
        setCurrentStage(1);
      } else {
        setError(data.detail || 'Failed to generate script');
      }
    } catch (err) {
      setError('Connection to backend failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleRefineScript = async () => {
    if (!refineFeedback.trim()) return;
    setLoading(true);
    setLoadingMessage('Updating script based on feedback...');
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/script/refine`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_script: script,
          feedback: refineFeedback,
          model,
        }),
      });
      const data = await res.json();
      if (data.success) {
        setScript(data.script);
        setRefineFeedback('');
      } else {
        setError(data.detail || 'Failed to refine script');
      }
    } catch (err) {
      setError('Connection to backend failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateScenes = async () => {
    setLoading(true);
    setLoadingMessage('Deconstructing script into scene visual prompts & audio...');
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/scenes/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ script, model }),
      });
      const data = await res.json();
      if (data.success) {
        setScenes(data.scenes);
        setCurrentStage(2);
      } else {
        setError(data.detail || 'Failed to generate scenes');
      }
    } catch (err) {
      setError('Connection to backend failed.');
    } finally {
      setLoading(false);
    }
  };

  const copyToClipboard = (text, idx) => {
    navigator.clipboard.writeText(text);
    setCopiedIndex(idx);
    setTimeout(() => setCopiedIndex(null), 2000);
  };

  // Get current page of 10 topics from the total 30 topics
  const displayedTopics = allTopics.slice(currentPage * 10, (currentPage + 1) * 10);
  const totalPages = Math.ceil(allTopics.length / 10);

  const handleNextPage = () => {
    if (totalPages > 0) {
      setCurrentPage((prev) => (prev + 1) % totalPages);
      setSelectedTopic(null);
    }
  };

  const getRollBadgeColor = (roll) => {
    return roll === 'A-Roll' ? '#10b981' : '#f59e0b';
  };

  const getAssetBadgeColor = (type) => {
    switch (type) {
      case 'Video': return '#3b82f6';
      case 'Photo': return '#ec4899';
      case 'Graphic': return '#8b5cf6';
      default: return '#6b7280';
    }
  };

  const toggleAssetCompleted = (path) => {
    setCompletedAssets(prev => ({
      ...prev,
      [path]: !prev[path]
    }));
  };

  const folderStructure = {
    'A-Roll': { Video: [], Photo: [], Graphic: [] },
    'B-Roll': { Video: [], Photo: [], Graphic: [] }
  };

  scenes.forEach(scene => {
    const roll = scene.roll_type === 'A-Roll' ? 'A-Roll' : 'B-Roll';
    const asset = ['Video', 'Photo', 'Graphic'].includes(scene.asset_type) ? scene.asset_type : 'Video';
    folderStructure[roll][asset].push(scene);
  });

  return (
    <div className="app-container">
      {/* Header */}
      <header className="header">
        <div className="logo-section">
          <div className="logo-icon">
            <span style={{ fontSize: '1.25rem' }}>🎬</span>
          </div>
          <div>
            <h1 className="logo-text">YouTube Assistant</h1>
          </div>
          <span className="logo-badge">
            {isMocked ? 'Offline Mode (Mock)' : 'Remote Ollama Connected'}
          </span>
        </div>

        <div className="header-controls">
          <div className="model-selector">
            {models.map((m) => {
              let displayLabel = m.split(':')[0].toUpperCase();
              if (m.startsWith('groq:')) {
                const actual = m.replace('groq:', '');
                if (actual.includes('llama')) displayLabel = 'GROQ-LLAMA';
                else if (actual.includes('gemma')) displayLabel = 'GROQ-GEMMA';
                else if (actual.includes('mixtral')) displayLabel = 'GROQ-MIXTRAL';
                else displayLabel = actual.toUpperCase();
              }
              return (
                <button
                  key={m}
                  className={`model-option ${model === m ? 'active' : ''}`}
                  onClick={() => setModel(m)}
                  title={m}
                >
                  {displayLabel}
                </button>
              );
            })}
          </div>
        </div>
      </header>

      {/* Main App Dashboard */}
      <main className="main-content">
        {/* Timeline Progress */}
        <div className="timeline">
          <div
            className="timeline-progress"
            style={{ width: `${(currentStage / 2) * 100}%` }}
          />
          <div
            className={`timeline-step ${currentStage >= 0 ? 'active' : ''} ${
              currentStage > 0 ? 'completed' : ''
            }`}
            onClick={() => currentStage > 0 && setCurrentStage(0)}
          >
            1
            <span className="step-label">Find Topics</span>
          </div>
          <div
            className={`timeline-step ${currentStage >= 1 ? 'active' : ''} ${
              currentStage > 1 ? 'completed' : ''
            }`}
            onClick={() => currentStage > 1 && setCurrentStage(1)}
          >
            2
            <span className="step-label">Draft Script</span>
          </div>
          <div
            className={`timeline-step ${currentStage >= 2 ? 'active' : ''}`}
          >
            3
            <span className="step-label">Scene Cues</span>
          </div>
        </div>

        {error && (
          <div
            style={{
              background: 'rgba(239, 68, 68, 0.1)',
              border: '1px solid rgba(239, 68, 68, 0.2)',
              color: '#f87171',
              padding: '1rem',
              borderRadius: '8px',
              marginBottom: '2rem',
              fontSize: '0.9rem',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
            }}
          >
            <span>{error}</span>
            <button
              onClick={() => setError(null)}
              style={{
                background: 'transparent',
                border: 'none',
                color: '#f87171',
                cursor: 'pointer',
                fontWeight: 'bold',
              }}
            >
              ✕
            </button>
          </div>
        )}

        {loading ? (
          <div className="loading-container glass-card">
            <div className="spinner"></div>
            <p className="loading-text">{loadingMessage}</p>
          </div>
        ) : (
          <div className="dashboard-grid">
            {/* STAGE 0: TOPICS DISCOVERY */}
            {currentStage === 0 && (
              <div className="glass-card">
                <div className="card-header">
                  <div>
                    <h2 className="card-title">Discover Trending Content</h2>
                    <p className="card-subtitle">
                      Subagent pipeline queries daily YouTube feeds, strips political content, and ranks Bengali language appeal.
                    </p>
                  </div>
                  <div className="flex-gap">
                    {allTopics.length > 0 && (
                      <button className="btn btn-secondary" onClick={handleNextPage}>
                        🔄 Refresh (Next 10)
                      </button>
                    )}
                    <button className="btn btn-primary" onClick={handleFetchTrends}>
                      ⚡ Load Raw Feeds
                    </button>
                  </div>
                </div>

                {allTopics.length > 0 ? (
                  <>
                    <div style={{ marginBottom: '1rem', display: 'flex', justifyContent: 'space-between', fontSize: '0.9rem', color: 'var(--text-muted)' }}>
                      <span>Showing topics {currentPage * 10 + 1} - {Math.min((currentPage + 1) * 10, allTopics.length)} of {allTopics.length}</span>
                      <span>Page {currentPage + 1} of {totalPages}</span>
                    </div>

                    <div className="trends-container">
                      {displayedTopics.map((item) => (
                        <div
                          key={item.rank}
                          className={`trend-card ${
                            selectedTopic?.rank === item.rank ? 'selected' : ''
                          }`}
                          onClick={() => setSelectedTopic(item)}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                            <div className="trend-rank">0{item.rank}</div>
                            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                              <span style={{ fontSize: '0.75rem', background: 'var(--bg-primary)', padding: '0.2rem 0.5rem', borderRadius: '4px', border: '1px solid rgba(255,255,255,0.05)', color: 'var(--text-muted)' }}>
                                {item.source.toUpperCase()}
                              </span>
                              <span style={{ fontSize: '0.75rem', background: 'var(--accent-light)', color: '#a78bfa', padding: '0.2rem 0.5rem', borderRadius: '4px' }}>
                                {item.category}
                              </span>
                            </div>
                          </div>

                          <h3 className="trend-title">{item.title}</h3>
                          <p className="trend-desc">{item.description}</p>
                          
                          <div style={{ marginBottom: '1rem' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.25rem' }}>
                              <span>Engagement Potential</span>
                              <span style={{ color: '#22d3ee', fontWeight: 'bold' }}>{item.engagement_score}% 🔥</span>
                            </div>
                            <div style={{ width: '100%', height: '4px', background: 'rgba(255,255,255,0.05)', borderRadius: '2px', overflow: 'hidden' }}>
                              <div style={{ width: `${item.engagement_score}%`, height: '100%', background: 'var(--accent-gradient)' }}></div>
                            </div>
                          </div>

                          <div className="trend-reason">
                            <span>📊</span>
                            <span>{item.analytical_reasoning}</span>
                          </div>
                        </div>
                      ))}
                    </div>

                    <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '1rem' }}>
                      <button
                        className="btn btn-secondary"
                        disabled
                        style={{ opacity: 0.5, cursor: 'not-allowed' }}
                      >
                        🎥 Generate Long Video Script (Disabled)
                      </button>
                      <button
                        className="btn btn-primary"
                        disabled={!selectedTopic}
                        onClick={() => handleGenerateScript('short')}
                      >
                        ⚡ Generate Short Video Script (&lt; 60s)
                      </button>
                    </div>
                  </>
                ) : (
                  <div
                    style={{
                      textAlign: 'center',
                      padding: '4rem 2rem',
                      color: 'var(--text-muted)',
                    }}
                  >
                    <span style={{ fontSize: '3rem', display: 'block', marginBottom: '1rem' }}>
                      🔍
                    </span>
                    <p>No topics loaded yet. Click the "Load Raw Feeds" button above to execute the agents.</p>
                  </div>
                )}
              </div>
            )}

            {/* STAGE 1: SCRIPT DRAFTING & REFINE */}
            {currentStage === 1 && (
              <div className="glass-card">
                <div className="card-header">
                  <div>
                    <h2 className="card-title">Bengali Youtube Script Editor</h2>
                    <p className="card-subtitle">
                      Edit the generated script manually or submit conversational feedback to refine it using {model.split(':')[0]}.
                    </p>
                  </div>
                  <div className="flex-gap">
                    <button className="btn btn-secondary" onClick={() => setCurrentStage(0)}>
                      Back
                    </button>
                    <button className="btn btn-primary" onClick={handleGenerateScenes}>
                      Breakdown Scenes ➜
                    </button>
                  </div>
                </div>

                <div className="script-layout">
                  <div className="structured-script-editor">
                    {/* Header Card (Title, Style, Tone) */}
                    <div className="script-header-card">
                      <h3 style={{ fontSize: '1.1rem', fontWeight: 600, borderBottom: '1px solid var(--border-color)', paddingBottom: '0.5rem', marginBottom: '0.5rem' }}>
                        📋 Script Metadata
                      </h3>
                      <div className="input-group">
                        <label className="input-label">ভিডিওর শিরোনাম (Video Title)</label>
                        <input
                          type="text"
                          className="input-field-styled"
                          value={parsedScript.title}
                          onChange={(e) => handleUpdateHeader('title', e.target.value)}
                          placeholder="ভিডিওর শিরোনাম..."
                        />
                      </div>
                      <div className="input-row-2col">
                        <div className="input-group">
                          <label className="input-label">ধরণ (Style/Category)</label>
                          <input
                            type="text"
                            className="input-field-styled"
                            value={parsedScript.style}
                            onChange={(e) => handleUpdateHeader('style', e.target.value)}
                            placeholder="ধরণ..."
                          />
                        </div>
                        <div className="input-group">
                          <label className="input-label">টোন (Tone)</label>
                          <input
                            type="text"
                            className="input-field-styled"
                            value={parsedScript.tone}
                            onChange={(e) => handleUpdateHeader('tone', e.target.value)}
                            placeholder="টোন..."
                          />
                        </div>
                      </div>
                    </div>

                    {/* Timeline Scene Cards */}
                    {parsedScript.scenes && parsedScript.scenes.map((scene, idx) => (
                      <div key={idx} className="script-scene-card">
                        <div className="script-scene-card-header">
                          <span className="script-scene-number">🎬 Scene #{idx + 1}</span>
                          <div className="input-group" style={{ flexDirection: 'row', alignItems: 'center', gap: '0.5rem' }}>
                            <label className="input-label" style={{ marginBottom: 0 }}>ট্যাগ/সময়:</label>
                            <input
                              type="text"
                              className="input-field-styled"
                              style={{ width: '120px', padding: '0.4rem 0.75rem', fontSize: '0.85rem' }}
                              value={scene.timestamp}
                              onChange={(e) => handleUpdateScene(idx, 'timestamp', e.target.value)}
                              placeholder="[০:০০ - ০:১০]"
                            />
                          </div>
                        </div>

                        <div className="input-group">
                          <label className="input-label">সেকশন (Section Label)</label>
                          <input
                            type="text"
                            className="input-field-styled"
                            value={scene.section}
                            onChange={(e) => handleUpdateScene(idx, 'section', e.target.value)}
                            placeholder="যেমন: হুক, সমস্যা, সমাধান..."
                          />
                        </div>

                        <div className="input-group">
                          <label className="input-label">ভিজুয়াল (Visual Description - English)</label>
                          <textarea
                            className="textarea-field-styled"
                            value={scene.visual}
                            onChange={(e) => handleUpdateScene(idx, 'visual', e.target.value)}
                            placeholder="Visual setup details in English..."
                          />
                        </div>

                        <div className="input-row-2col">
                          <div className="input-group">
                            <label className="input-label">ব্যাকগ্রাউন্ড মিউজিক (Background Music Cue)</label>
                            <input
                              type="text"
                              className="input-field-styled"
                              value={scene.bg_music}
                              onChange={(e) => handleUpdateScene(idx, 'bg_music', e.target.value)}
                              placeholder="যেমন: হালকা ও আকর্ষক পপ মিউজিক..."
                            />
                          </div>
                          <div className="input-group">
                            <label className="input-label">ভয়েস-ওভার (Voice-over Narration)</label>
                            <textarea
                              className="textarea-field-styled"
                              value={scene.voice_over}
                              onChange={(e) => handleUpdateScene(idx, 'voice_over', e.target.value)}
                              placeholder="ভয়েস-ওভার নেরেশন..."
                              style={{ minHeight: '80px' }}
                            />
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="refinement-sidebar">
                    <h3 style={{ fontSize: '1.1rem', fontWeight: 600 }}>Refine Script</h3>
                    <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                      Provide instructions like: "make it funnier", "explain technical terms simply", or "adjust the narration pacing".
                    </p>
                    <textarea
                      className="refinement-input"
                      value={refineFeedback}
                      onChange={(e) => setRefineFeedback(e.target.value)}
                      placeholder="e.g., Make the intro more suspenseful..."
                    />
                    <button
                      className="btn btn-primary"
                      disabled={!refineFeedback.trim()}
                      onClick={handleRefineScript}
                      style={{ width: '100%' }}
                    >
                      ⚡ Apply Feedback
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* STAGE 2: SCENE BREAKDOWN & IMAGE PROMPTS */}
            {currentStage === 2 && (
              <div className="glass-card">
                <div className="card-header" style={{ marginBottom: '1rem' }}>
                  <div>
                    <h2 className="card-title">Visual Scene Breakdown & Assets</h2>
                    <p className="card-subtitle">
                      Your script mapped into visual scene details, categorized for video editing rolls.
                    </p>
                  </div>
                  <div className="flex-gap">
                    <button className="btn btn-secondary" onClick={() => setCurrentStage(1)}>
                      Back to Script
                    </button>
                    <button
                      className="btn btn-primary"
                      onClick={() => {
                        setCurrentStage(0);
                        setAllTopics([]);
                        setSelectedTopic(null);
                        setScript('');
                        setScenes([]);
                        setCurrentPage(0);
                        setScenesTab('storyboard');
                        setCompletedAssets({});
                      }}
                    >
                      Start New Project
                    </button>
                  </div>
                </div>

                {/* Sub-navigation Tabs */}
                <div className="scenes-tabs" style={{ display: 'flex', gap: '1rem', borderBottom: '1px solid var(--border-color)', paddingBottom: '0.75rem', marginBottom: '2rem' }}>
                  <button 
                    className={`tab-btn ${scenesTab === 'storyboard' ? 'active' : ''}`}
                    onClick={() => setScenesTab('storyboard')}
                    style={{
                      background: 'transparent',
                      border: 'none',
                      color: scenesTab === 'storyboard' ? 'var(--accent)' : 'var(--text-muted)',
                      borderBottom: scenesTab === 'storyboard' ? '2px solid var(--accent)' : '2px solid transparent',
                      padding: '0.5rem 1rem',
                      cursor: 'pointer',
                      fontWeight: '600',
                      fontSize: '0.95rem',
                      transition: 'var(--transition)'
                    }}
                  >
                    🎬 Storyboard Timeline
                  </button>
                  <button 
                    className={`tab-btn ${scenesTab === 'folder-checklist' ? 'active' : ''}`}
                    onClick={() => setScenesTab('folder-checklist')}
                    style={{
                      background: 'transparent',
                      border: 'none',
                      color: scenesTab === 'folder-checklist' ? 'var(--accent)' : 'var(--text-muted)',
                      borderBottom: scenesTab === 'folder-checklist' ? '2px solid var(--accent)' : '2px solid transparent',
                      padding: '0.5rem 1rem',
                      cursor: 'pointer',
                      fontWeight: '600',
                      fontSize: '0.95rem',
                      transition: 'var(--transition)'
                    }}
                  >
                    📁 Folder Asset Checklist
                  </button>
                </div>

                {scenesTab === 'storyboard' ? (
                  <div className="scenes-grid">
                    {scenes.map((scene, idx) => (
                      <div key={idx} className="scene-card">
                        <div className="scene-media">
                          <span className="scene-number-badge">#0{scene.scene_number}</span>
                          <div className="icon-placeholder">
                            {scene.roll_type === 'A-Roll' ? '🎙️' : '🎬'}
                          </div>
                          <span className="scene-duration">⏳ {scene.duration} Seconds</span>
                          
                          <div style={{ marginTop: '1rem', display: 'flex', flexDirection: 'column', gap: '0.4rem', width: '100%', alignItems: 'center' }}>
                            <span style={{ fontSize: '0.75rem', background: `${getRollBadgeColor(scene.roll_type)}20`, color: getRollBadgeColor(scene.roll_type), border: `1px solid ${getRollBadgeColor(scene.roll_type)}40`, padding: '0.2rem 0.6rem', borderRadius: '4px', fontWeight: '600' }}>
                              {scene.roll_type}
                            </span>
                            <span style={{ fontSize: '0.75rem', background: `${getAssetBadgeColor(scene.asset_type)}20`, color: getAssetBadgeColor(scene.asset_type), border: `1px solid ${getAssetBadgeColor(scene.asset_type)}40`, padding: '0.2rem 0.6rem', borderRadius: '4px', fontWeight: '600' }}>
                              {scene.asset_type}
                            </span>
                          </div>
                        </div>

                        <div className="scene-details">
                          <div className="scene-text-block">
                            <h4>Visual Setup (Bengali/English Description)</h4>
                            <p className="scene-visual-desc">{scene.description}</p>
                          </div>

                          <div className="scene-text-block">
                            <h4>Narration Audio Text</h4>
                            <p className="scene-narration" style={{ borderLeft: `3px solid ${getRollBadgeColor(scene.roll_type)}`, color: scene.roll_type === 'A-Roll' ? '#a78bfa' : '#38bdf8', background: scene.roll_type === 'A-Roll' ? 'rgba(167, 139, 250, 0.04)' : 'rgba(56, 189, 248, 0.04)' }}>
                              {scene.narration}
                            </p>
                          </div>

                          {scene.bg_music && (
                            <div className="scene-text-block">
                              <h4>Background Music</h4>
                              <p className="scene-bg-music" style={{ color: 'var(--text-muted)', fontSize: '0.9rem', fontStyle: 'italic' }}>🎵 {scene.bg_music}</p>
                            </div>
                          )}

                          <div className="scene-text-block">
                            <h4>Stable Diffusion Prompt (English)</h4>
                            <div className="scene-prompt-box">
                              <span style={{ wordBreak: 'break-all' }}>{scene.image_prompt}</span>
                              <button
                                className="copy-btn"
                                onClick={() => copyToClipboard(scene.image_prompt, idx)}
                                title="Copy prompt to clipboard"
                              >
                                {copiedIndex === idx ? '✓ Copied' : '📋'}
                              </button>
                            </div>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="folder-explorer-layout" style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '2rem' }}>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '2rem' }}>
                      
                      <div className="folder-tree-card" style={{ background: 'var(--bg-secondary)', border: 'var(--border-light)', borderRadius: '12px', padding: '1.5rem' }}>
                        <div className="tree-header" style={{ marginBottom: '1rem', fontSize: '0.9rem', color: 'var(--text-muted)', borderBottom: '1px solid var(--border-color)', paddingBottom: '0.5rem' }}>
                          📁 <span>project_root /</span>
                        </div>
                        
                        <div className="folder-tree" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                          {Object.keys(folderStructure).map(roll => {
                            const hasAssetsInRoll = Object.values(folderStructure[roll]).some(arr => arr.length > 0);
                            if (!hasAssetsInRoll) return null;
                            
                            return (
                              <div key={roll} style={{ paddingLeft: '0.5rem', borderLeft: '1px dashed var(--border-color)' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: '700', fontSize: '1rem', color: getRollBadgeColor(roll), marginBottom: '0.5rem' }}>
                                  📁 <span>{roll}</span>
                                </div>
                                
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', paddingLeft: '1.25rem' }}>
                                  {Object.keys(folderStructure[roll]).map(asset => {
                                    const files = folderStructure[roll][asset];
                                    if (files.length === 0) return null;
                                    
                                    return (
                                      <div key={asset} style={{ borderLeft: '1px dashed var(--border-color)', paddingLeft: '0.5rem' }}>
                                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: '600', fontSize: '0.9rem', color: getAssetBadgeColor(asset), marginBottom: '0.5rem' }}>
                                          📁 <span>{asset}</span>
                                        </div>
                                        
                                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', paddingLeft: '1.25rem' }}>
                                          {files.map(file => {
                                            const fileExt = file.asset_type === 'Graphic' ? 'Overlay.png' : file.asset_type === 'Photo' ? 'Image.png' : 'Footage.mp4';
                                            const fileName = `Scene_${String(file.scene_number).padStart(2, '0')}_${fileExt}`;
                                            const filePath = `${roll}/${asset}/${fileName}`;
                                            const isCompleted = !!completedAssets[filePath];
                                            
                                            return (
                                              <div key={file.scene_number} style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', background: isCompleted ? 'rgba(16, 185, 129, 0.05)' : 'rgba(255, 255, 255, 0.02)', border: isCompleted ? '1px solid rgba(16, 185, 129, 0.2)' : '1px solid var(--border-color)', borderRadius: '8px', padding: '1rem', transition: 'var(--transition)' }}>
                                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer', fontWeight: '500', fontSize: '0.9rem', textDecoration: isCompleted ? 'line-through' : 'none', color: isCompleted ? 'var(--text-muted)' : 'var(--text-main)' }}>
                                                    <input
                                                      type="checkbox"
                                                      checked={isCompleted}
                                                      onChange={() => toggleAssetCompleted(filePath)}
                                                      style={{ width: '16px', height: '16px', accentColor: 'var(--accent)', cursor: 'pointer' }}
                                                    />
                                                    📄 <span>{fileName}</span>
                                                  </label>
                                                  <span style={{ fontSize: '0.8rem', background: 'rgba(255,255,255,0.05)', color: 'var(--text-muted)', padding: '0.1rem 0.4rem', borderRadius: '4px' }}>
                                                    ⏳ {file.duration}s
                                                  </span>
                                                </div>
                                                
                                                <div style={{ paddingLeft: '1.5rem', display: 'flex', flexDirection: 'column', gap: '0.4rem', fontSize: '0.85rem' }}>
                                                  <div style={{ color: 'var(--text-muted)' }}>
                                                    <strong style={{ color: 'var(--text-main)' }}>Visual Setup:</strong> {file.description}
                                                  </div>
                                                  <div style={{ color: 'var(--text-muted)' }}>
                                                    <strong style={{ color: 'var(--text-main)' }}>Audio Narration:</strong> <span style={{ fontStyle: 'italic', color: file.roll_type === 'A-Roll' ? '#a78bfa' : '#38bdf8' }}>"{file.narration}"</span>
                                                  </div>
                                                  {file.bg_music && (
                                                    <div style={{ color: 'var(--text-muted)' }}>
                                                      <strong style={{ color: 'var(--text-main)' }}>Background Music:</strong> <span style={{ fontStyle: 'italic', color: 'var(--text-muted)' }}>🎵 {file.bg_music}</span>
                                                    </div>
                                                  )}
                                                  
                                                  <div className="scene-prompt-box" style={{ marginTop: '0.5rem', background: 'rgba(0,0,0,0.4)', borderRadius: '4px', padding: '0.3rem 0.6rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                                    <span style={{ fontSize: '0.75rem', color: '#38bdf8', fontFamily: 'monospace', wordBreak: 'break-all' }}>{file.image_prompt}</span>
                                                    <button
                                                      className="copy-btn"
                                                      onClick={() => copyToClipboard(file.image_prompt, file.scene_number + 100)}
                                                      title="Copy Prompt"
                                                      style={{ padding: '0.1rem 0.3rem' }}
                                                    >
                                                      {copiedIndex === (file.scene_number + 100) ? '✓' : '📋'}
                                                    </button>
                                                  </div>
                                                </div>
                                              </div>
                                            );
                                          })}
                                        </div>
                                      </div>
                                    );
                                  })}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                      
                      <div className="folder-summary-card" style={{ background: 'var(--bg-secondary)', border: 'var(--border-light)', borderRadius: '12px', padding: '1.5rem' }}>
                        <h3 style={{ fontSize: '1.2rem', fontWeight: '700', marginBottom: '0.5rem' }}>Video Editing Directory Tree</h3>
                        <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
                          Create these folders locally and place the matching assets into them for seamless video compilation:
                        </p>
                        <div style={{ background: 'rgba(0,0,0,0.3)', padding: '1rem', borderRadius: '8px', fontFamily: 'monospace', fontSize: '0.85rem', color: '#a78bfa', border: '1px solid var(--border-color)', whiteSpace: 'pre-wrap', lineHeight: '1.5' }}>
{`📂 [Project Root]/
├── 📂 A-Roll/ (Main Host Talking Head)
│   ${folderStructure['A-Roll']['Video'].length > 0 ? '├── 📂 Video/ (Footage files)\n' : ''}${folderStructure['A-Roll']['Photo'].length > 0 ? '├── 📂 Photo/ (Still photos)\n' : ''}${folderStructure['A-Roll']['Graphic'].length > 0 ? '└── 📂 Graphic/ (Host overlays)\n' : ''}└── 📂 B-Roll/ (Supporting Footage & Images)
    ${folderStructure['B-Roll']['Video'].length > 0 ? '├── 📂 Video/ (B-Roll video clips)\n' : ''}${folderStructure['B-Roll']['Photo'].length > 0 ? '├── 📂 Photo/ (Overlay images)\n' : ''}${folderStructure['B-Roll']['Graphic'].length > 0 ? '└── 📂 Graphic/ (Lower thirds, animation assets)\n' : ''}`}
                        </div>

                        <div className="progress-card" style={{ marginTop: '1.5rem', background: 'var(--bg-tertiary)', padding: '1.25rem', borderRadius: '8px', border: '1px solid var(--border-color)' }}>
                          <h4 style={{ fontSize: '0.95rem', fontWeight: '600', marginBottom: '0.5rem' }}>Folder Asset Checklist Progress</h4>
                          {(() => {
                            let totalFiles = 0;
                            let completedCount = 0;
                            Object.keys(folderStructure).forEach(roll => {
                              Object.keys(folderStructure[roll]).forEach(asset => {
                                const files = folderStructure[roll][asset];
                                totalFiles += files.length;
                                files.forEach(file => {
                                  const fileExt = file.asset_type === 'Graphic' ? 'Overlay.png' : file.asset_type === 'Photo' ? 'Image.png' : 'Footage.mp4';
                                  const fileName = `Scene_${String(file.scene_number).padStart(2, '0')}_${fileExt}`;
                                  const filePath = `${roll}/${asset}/${fileName}`;
                                  if (completedAssets[filePath]) {
                                    completedCount++;
                                  }
                                });
                              });
                            });
                            
                            const pct = totalFiles > 0 ? Math.round((completedCount / totalFiles) * 100) : 0;
                            
                            return (
                              <>
                                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: '0.4rem' }}>
                                  <span>{completedCount} of {totalFiles} assets collected</span>
                                  <span style={{ color: pct === 100 ? '#10b981' : 'var(--accent)', fontWeight: 'bold' }}>{pct}% Ready</span>
                                </div>
                                <div style={{ width: '100%', height: '8px', background: 'rgba(255,255,255,0.05)', borderRadius: '4px', overflow: 'hidden' }}>
                                  <div style={{ width: `${pct}%`, height: '100%', background: 'var(--accent-gradient)', borderRadius: '4px', transition: 'var(--transition)' }}></div>
                                </div>
                              </>
                            );
                          })()}
                        </div>
                      </div>

                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
