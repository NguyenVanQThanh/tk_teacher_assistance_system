// File Name: StudentDetailModal.jsx
// Description: Full-screen modal presenting student performance analytics with multi-axis radar chart for homeroom classes or 3-axis cognitive competency radar for subject classes.
// Created At: 2026-08-31
// Created By: Tam Khang
// Updated At: 2026-12-15
// Updated By: Tam Khang

import useAcademicYear from '../../hooks/useAcademicYear';
import React, { useState, useMemo, useEffect } from 'react';
import { 
  X, 
  BookOpen, 
  Sparkles, 
  Layers, 
  CheckCircle2,
  CheckCheck,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ArrowUpDown,
  Filter,
  Printer
} from 'lucide-react';
import StudentTranscriptPrintModal from './StudentTranscriptPrintModal';
import { getSubjectIdByName } from '../../utils/teacherSubjectHelper';
import { attemptsApi } from '../../services/api';
import './StudentDetailModal.css';

// Dynamic N-axis SVG Radar Chart Component (supports 3-criteria or 8-subject radar)
function DynamicRadarChart({
  size = 270,
  height = 230,
  values = [9.4, 9.0, 8.6],
  maxScore = 10,
  fillColor = "rgba(124, 58, 237, 0.2)",
  strokeColor = "#7C3AED",
  labels = ['Nhận biết', 'Thông hiểu', 'Vận dụng']
}) {
  const centerX = size / 2;
  const centerY = height / 2;
  const totalAxes = labels.length;
  // Radius calculation: generous padding to avoid label truncation
  const radius = totalAxes > 4 ? size * 0.23 : size * 0.27;
  const angleStep = (Math.PI * 2) / totalAxes;

  // Calculate coordinates for vertices
  const getCoordinates = (val, index) => {
    const angle = index * angleStep - Math.PI / 2;
    const r = (val / maxScore) * radius;
    const x = centerX + r * Math.cos(angle);
    const y = centerY + r * Math.sin(angle);
    return { x, y };
  };

  const levels = [0.33, 0.66, 1.0];

  const polygonPoints = values
    .map((val, idx) => {
      const { x, y } = getCoordinates(val, idx);
      return `${x},${y}`;
    })
    .join(' ');

  // Dynamic label coordinates around radar polygon perimeter
  const getLabelProps = (index) => {
    const angle = index * angleStep - Math.PI / 2;
    const cosVal = Math.cos(angle);
    const sinVal = Math.sin(angle);
    
    const labelDist = radius + (totalAxes > 4 ? 18 : 16);
    const x = centerX + labelDist * cosVal;
    let y = centerY + labelDist * sinVal;

    let textAnchor = 'middle';
    if (cosVal > 0.25) {
      textAnchor = 'start';
    } else if (cosVal < -0.25) {
      textAnchor = 'end';
    }

    if (sinVal > 0.6) {
      y += 3;
    } else if (sinVal < -0.6) {
      y -= 3;
    }

    return { x, y, textAnchor };
  };

  return (
    <div className="three-axis-radar-container">
      <svg width={size} height={height} viewBox={`0 0 ${size} ${height}`} overflow="visible">
        {/* Concentric Grid Polygons */}
        {levels.map((level, lvlIdx) => {
          const points = labels
            .map((_, idx) => {
              const { x, y } = getCoordinates(maxScore * level, idx);
              return `${x},${y}`;
            })
            .join(' ');
          return (
            <polygon
              key={`level-${lvlIdx}`}
              points={points}
              fill={lvlIdx === 0 ? (strokeColor === '#7C3AED' ? "rgba(245, 243, 255, 0.4)" : "rgba(239, 246, 255, 0.4)") : "none"}
              stroke="#E2E8F0"
              strokeWidth="1.2"
              strokeDasharray={lvlIdx === levels.length - 1 ? 'none' : '3,3'}
            />
          );
        })}

        {/* Axis Spokes */}
        {labels.map((_, idx) => {
          const { x: endX, y: endY } = getCoordinates(maxScore, idx);
          return (
            <line
              key={`axis-line-${idx}`}
              x1={centerX}
              y1={centerY}
              x2={endX}
              y2={endY}
              stroke="#CBD5E1"
              strokeWidth="1"
            />
          );
        })}

        {/* Data Polygon */}
        <polygon
          points={polygonPoints}
          fill={fillColor}
          stroke={strokeColor}
          strokeWidth="2.2"
          className="radar-data-polygon"
        />

        {/* Vertex Dots */}
        {values.map((val, idx) => {
          const { x, y } = getCoordinates(val, idx);
          return (
            <circle
              key={`dot-${idx}`}
              cx={x}
              cy={y}
              r="4"
              fill={strokeColor}
              stroke="#FFFFFF"
              strokeWidth="1.6"
            />
          );
        })}

        {/* Text Labels */}
        {labels.map((label, idx) => {
          const { x, y, textAnchor } = getLabelProps(idx);
          return (
            <text
              key={`axis-label-${idx}`}
              x={x}
              y={y}
              textAnchor={textAnchor}
              fontSize={totalAxes > 4 ? "11" : "12"}
              fontWeight="600"
              fill="#334155"
              fontFamily="inherit"
              dominantBaseline="central"
            >
              {label}
            </text>
          );
        })}
      </svg>
    </div>
  );
}

export default function StudentDetailModal({ 
  isOpen, 
  onClose, 
  student, 
  classInfo,
  isHomeroom = classInfo?.roleLabel === 'Lớp chủ nhiệm'
}) {
  const currentYear = useAcademicYear();
  if (!isOpen || !student) return null;

  const subjectOptions = [
    { id: 'all', name: 'Tất cả các môn' },
    { id: 'math', name: 'Toán học' },
    { id: 'physics', name: 'Vật lý' },
    { id: 'chemistry', name: 'Hóa học' },
    { id: 'literature', name: 'Ngữ văn' },
    { id: 'english', name: 'Tiếng Anh' },
    { id: 'biology', name: 'Sinh học' },
    { id: 'history', name: 'Lịch sử' },
    { id: 'informatics', name: 'Tin học' },
  ];

  // Resolve subject id safely from classInfo
  const resolvedClassSubjectId = useMemo(() => {
    if (classInfo?.subject && subjectOptions.some(s => s.id === classInfo.subject)) {
      return classInfo.subject;
    }
    if (classInfo?.subjectName) {
      return getSubjectIdByName(classInfo.subjectName);
    }
    return 'math';
  }, [classInfo]);

  // Determine default subject based on class mode
  const defaultSubjectId = isHomeroom ? 'all' : resolvedClassSubjectId;

  // 1. Subject filter state
  const [selectedSubject, setSelectedSubject] = useState(defaultSubjectId);

  // Sync selectedSubject when student or classInfo changes
  useEffect(() => {
    setSelectedSubject(isHomeroom ? 'all' : resolvedClassSubjectId);
  }, [isHomeroom, resolvedClassSubjectId]);

  // 2. Pagination state for both assignment cards
  const [classroomPage, setClassroomPage] = useState(1);
  const [aiPage, setAiPage] = useState(1);
  const itemsPerPage = 3;

  // 3. Sorting & Filtering state for Subject Final Scores Table
  const [scoreSortOrder, setScoreSortOrder] = useState('desc'); // 'desc' (cao đến thấp), 'asc', 'default'
  const [scoreRatingFilter, setScoreRatingFilter] = useState('all');
  const [showPrintModal, setShowPrintModal] = useState(false);
  const [analytics, setAnalytics] = useState(null);
  const [loadingAnalytics, setLoadingAnalytics] = useState(false);

  useEffect(() => {
    let isMounted = true;
    async function loadStudentAnalytics() {
      if (!student?.id) return;
      try {
        setLoadingAnalytics(true);
        const params = classInfo?.id ? { class_id: classInfo.id } : {};
        const res = await attemptsApi.getStudentAnalytics(student.id, params);
        if (isMounted) {
          setAnalytics(res || null);
        }
      } catch (err) {
        if (isMounted) {
          setAnalytics(null);
        }
      } finally {
        if (isMounted) {
          setLoadingAnalytics(false);
        }
      }
    }
    loadStudentAnalytics();
    return () => { isMounted = false; };
  }, [student?.id, classInfo?.id]);

  const currentSubjectObj = subjectOptions.find(s => s.id === selectedSubject) || 
    (isHomeroom ? subjectOptions[0] : (subjectOptions.find(s => s.id === resolvedClassSubjectId) || subjectOptions[1]));
  
  const subjectName = currentSubjectObj.name;
  const className = classInfo?.name || 'Lớp học';
  const isAllSubjects = isHomeroom && selectedSubject === 'all';

  const initialName = student.name
    ? student.name.split(' ').map(n => n[0]).slice(-2).join('').toUpperCase()
    : 'HS';

  const SUBJECT_BADGE_COLORS = {
    math: '#7C3AED',
    physics: '#2563EB',
    chemistry: '#059669',
    english: '#0284C7',
    literature: '#DC2626',
    biology: '#16A34A',
    informatics: '#9333EA',
    history: '#D97706',
    geography: '#0D9488',
    civics: '#4F46E5',
  };

  // Map DB per-subject analytics by normalized subject key
  const subjectStatsMap = useMemo(() => {
    const map = {};
    (analytics?.subjects || []).forEach((s) => {
      const key = getSubjectIdByName(s.subject_name || '');
      if (key) {
        map[key] = s;
      }
    });
    return map;
  }, [analytics]);

  const selectedSubjectStats = useMemo(() => {
    if (isAllSubjects) return null;
    return subjectStatsMap[selectedSubject] || null;
  }, [isAllSubjects, selectedSubject, subjectStatsMap]);

  // Multi-subject radar axes & DB-backed scores for homeroom all-subjects view
  const radarSubjectDefs = useMemo(() => [
    { id: 'math', shortLabel: 'Toán', fullName: 'Toán học', classDot: 'dot-purple', aiDot: 'dot-blue' },
    { id: 'physics', shortLabel: 'Vật lý', fullName: 'Vật lý', classDot: 'dot-lavender', aiDot: 'dot-violet' },
    { id: 'chemistry', shortLabel: 'Hóa học', fullName: 'Hóa học', classDot: 'dot-violet', aiDot: 'dot-lavender' },
    { id: 'english', shortLabel: 'Tiếng Anh', fullName: 'Tiếng Anh', classDot: 'dot-sky', aiDot: 'dot-sky' },
    { id: 'literature', shortLabel: 'Ngữ văn', fullName: 'Ngữ văn', classDot: 'dot-purple', aiDot: 'dot-blue' },
    { id: 'biology', shortLabel: 'Sinh học', fullName: 'Sinh học', classDot: 'dot-lavender', aiDot: 'dot-violet' },
    { id: 'history', shortLabel: 'Lịch sử', fullName: 'Lịch sử', classDot: 'dot-violet', aiDot: 'dot-sky' },
    { id: 'informatics', shortLabel: 'Tin học', fullName: 'Tin học', classDot: 'dot-indigo', aiDot: 'dot-indigo' },
  ], []);

  const allSubjectRadarLabels = useMemo(() => radarSubjectDefs.map((d) => d.shortLabel), [radarSubjectDefs]);

  const allSubjectClassroomRadarValues = useMemo(
    () => radarSubjectDefs.map((d) => subjectStatsMap[d.id]?.classroom_avg_score ?? 0),
    [radarSubjectDefs, subjectStatsMap]
  );

  const allSubjectAiRadarValues = useMemo(
    () => radarSubjectDefs.map((d) => subjectStatsMap[d.id]?.ai_avg_score ?? 0),
    [radarSubjectDefs, subjectStatsMap]
  );

  const allSubjectBreakdownList = useMemo(
    () => radarSubjectDefs.map((d) => ({
      name: d.fullName,
      classScore: subjectStatsMap[d.id]?.classroom_avg_score ?? null,
      aiScore: subjectStatsMap[d.id]?.ai_avg_score ?? null,
      classDot: d.classDot,
      aiDot: d.aiDot,
    })),
    [radarSubjectDefs, subjectStatsMap]
  );

  // Single-subject 3-criteria cognitive values from real DB graded questions
  const classroomCog = isAllSubjects ? analytics?.classroom_cognitive : selectedSubjectStats?.classroom_cognitive;
  const aiCog = isAllSubjects ? analytics?.ai_cognitive : selectedSubjectStats?.ai_cognitive;

  const singleSubjectClassroomCriteria = [
    classroomCog?.recognition ?? 0,
    classroomCog?.comprehension ?? 0,
    classroomCog?.application ?? 0,
  ];

  const singleSubjectAiCriteria = [
    aiCog?.recognition ?? 0,
    aiCog?.comprehension ?? 0,
    aiCog?.application ?? 0,
  ];

  // Real DB completion counts, average scores & cognitive breakdowns
  const classroomAvgVal = isAllSubjects
    ? (analytics?.classroom_avg_score ?? null)
    : (selectedSubjectStats?.classroom_avg_score ?? null);

  const classroomScores = {
    completedCount: isAllSubjects
      ? (analytics?.classroom_completed_count ?? 0)
      : (selectedSubjectStats?.classroom_completed_count ?? 0),
    totalCount: isAllSubjects
      ? (analytics?.classroom_total_count ?? 0)
      : (selectedSubjectStats?.classroom_total_count ?? 0),
    avgScore: classroomAvgVal,
    avgPercent: classroomAvgVal !== null ? Math.round(classroomAvgVal * 10) : null,
    recognition: classroomCog?.recognition ?? null,
    comprehension: classroomCog?.comprehension ?? null,
    application: classroomCog?.application ?? null,
  };

  const aiAvgVal = isAllSubjects
    ? (analytics?.ai_avg_score ?? null)
    : (selectedSubjectStats?.ai_avg_score ?? null);

  const aiScores = {
    completedCount: isAllSubjects
      ? (analytics?.ai_completed_count ?? 0)
      : (selectedSubjectStats?.ai_completed_count ?? 0),
    avgScore: aiAvgVal,
    avgPercent: aiAvgVal !== null ? Math.round(aiAvgVal * 10) : null,
    recognition: aiCog?.recognition ?? null,
    comprehension: aiCog?.comprehension ?? null,
    application: aiCog?.application ?? null,
  };

  const formatScoreOutOfTen = (val) => (val !== null && val !== undefined ? `${Number(val).toFixed(1)}/10` : '--');

  const mapAssignmentRecord = (rec) => {
    const fmt = (d) => (d ? new Date(d).toLocaleString('vi-VN') : '--');
    const subjId = getSubjectIdByName(rec.subject_name || '');
    const scoredAttempts = (rec.attempts || []).filter((a) => a.score !== null && a.score !== undefined);
    return {
      id: rec.assignment_id,
      subjectId: subjId,
      subjectName: rec.subject_name || '--',
      badgeColor: SUBJECT_BADGE_COLORS[subjId] || '#7C3AED',
      title: rec.title || 'Bài tập',
      attemptsCount: rec.attempts_count || 0,
      attemptsDetails: scoredAttempts.map((a, i) => ({
        attempt: i + 1,
        score: Number(a.score),
        submittedAt: fmt(a.end_time || a.start_time),
      })),
      bestScore: rec.best_score !== null && rec.best_score !== undefined ? Number(rec.best_score) : null,
      status: rec.status || 'Chưa hoàn thành',
    };
  };

  const allMasterClassroomAssignments = useMemo(
    () => (analytics?.classroom_assignments || []).map(mapAssignmentRecord),
    [analytics]
  );

  const allMasterAiAssignments = useMemo(
    () => (analytics?.ai_assignments || []).map(mapAssignmentRecord),
    [analytics]
  );

  // Filtered assignments based on current subject filter
  const visibleClassroomAssignments = useMemo(() => {
    if (isAllSubjects) {
      return allMasterClassroomAssignments;
    }
    return allMasterClassroomAssignments.filter(item => item.subjectId === selectedSubject);
  }, [isAllSubjects, selectedSubject, allMasterClassroomAssignments]);

  const visibleAiAssignments = useMemo(() => {
    if (isAllSubjects) {
      return allMasterAiAssignments;
    }
    return allMasterAiAssignments.filter(item => item.subjectId === selectedSubject);
  }, [isAllSubjects, selectedSubject, allMasterAiAssignments]);

  // Paginated slices for Classroom & AI assignments
  const totalClassroomPages = Math.max(1, Math.ceil(visibleClassroomAssignments.length / itemsPerPage));
  const pagedClassroomList = visibleClassroomAssignments.slice(
    (classroomPage - 1) * itemsPerPage,
    classroomPage * itemsPerPage
  );

  const totalAiPages = Math.max(1, Math.ceil(visibleAiAssignments.length / itemsPerPage));
  const pagedAiList = visibleAiAssignments.slice(
    (aiPage - 1) * itemsPerPage,
    aiPage * itemsPerPage
  );

  // 3. Real DB-backed subject summary scores table
  const rawSubjectScores = useMemo(() => {
    const classifyRating = (score) => {
      if (score === null || score === undefined) {
        return { rating: 'Chưa có điểm', ratingCode: 'none' };
      }
      if (score >= 8.0) return { rating: 'Đạt chuẩn giỏi', ratingCode: 'excellent' };
      if (score >= 6.5) return { rating: 'Đạt chuẩn khá', ratingCode: 'good' };
      if (score >= 5.0) return { rating: 'Đạt chuẩn TB', ratingCode: 'average' };
      return { rating: 'Cần cố gắng', ratingCode: 'weak' };
    };

    return (analytics?.subjects || []).map((s) => {
      const key = getSubjectIdByName(s.subject_name || '') || String(s.subject_id || s.subject_name);
      const { rating, ratingCode } = classifyRating(s.overall_avg_score);
      return {
        id: key,
        name: s.subject_name,
        classroomCompleted: s.classroom_completed_count ?? 0,
        classroomTotal: s.classroom_total_count ?? 0,
        classroomAvg: s.classroom_avg_score ?? null,
        aiCompleted: s.ai_completed_count ?? 0,
        aiAvg: s.ai_avg_score ?? null,
        overallAvg: s.overall_avg_score ?? null,
        rating,
        ratingCode,
      };
    });
  }, [analytics]);

  // Filter & Sort Subject Final Scores
  const filteredAndSortedSubjectScores = useMemo(() => {
    let list = isHomeroom
      ? [...rawSubjectScores]
      : rawSubjectScores.filter(item => item.id === selectedSubject);

    if (isHomeroom) {
      if (scoreRatingFilter !== 'all') {
        list = list.filter(item => item.ratingCode === scoreRatingFilter);
      }

      if (scoreSortOrder === 'desc') {
        list.sort((a, b) => (b.overallAvg ?? -1) - (a.overallAvg ?? -1));
      } else if (scoreSortOrder === 'asc') {
        list.sort((a, b) => (a.overallAvg ?? 999) - (b.overallAvg ?? 999));
      }
    }

    return list;
  }, [rawSubjectScores, scoreSortOrder, scoreRatingFilter, isHomeroom, selectedSubject]);

  return (
    <div className="student-modal-overlay">
      <div className="student-modal-window">
        {/* Top Header: Student Info on Left & Close on Right */}
        <header className="student-modal-topbar">
          <div className="topbar-left">
            <div className="topbar-brand">
              <div className="brand-logo-icon">
                <Layers size={18} color="#FFFFFF" />
              </div>
              <span className="brand-title">Academic Clarity LMS</span>
            </div>

            <div className="topbar-divider"></div>

            {/* Student Info in Top-Left Header */}
            <div className="student-header-pill">
              <div className="student-avatar-small">
                {initialName}
              </div>
              <div className="student-pill-text">
                <span className="student-pill-name">{student.name}</span>
                <span className="student-pill-code">Mã HS: {student.code}</span>
              </div>
            </div>
          </div>

          <div className="topbar-right">
            <span className="class-badge-topbar">{className}</span>
            {/* Close Button */}
            <button 
              type="button" 
              className="btn-modal-close"
              onClick={onClose}
              title="Đóng cửa sổ"
            >
              <X size={20} />
            </button>
          </div>
        </header>

        {/* Scrollable Content Body */}
        <div className="student-modal-content">
          {/* Main Title Section */}
          <div className="modal-title-row">
            <div className="title-text-group">
              <h1 className="modal-page-title">
                Bảng theo dõi năng lực học sinh: Học kỳ 1, {(classInfo?.term || currentYear.value).replace('-', '–')}
              </h1>
              <p className="modal-page-subtitle">
                {isHomeroom && selectedSubject === 'all'
                  ? 'Chi tiết kết quả làm bài tập, biểu đồ năng lực theo chuẩn kiến thức và bảng điểm tổng hợp tất cả các môn.'
                  : `Chi tiết kết quả làm bài tập, biểu đồ năng lực theo 3 mức độ nhận thức (Nhận biết, Thông hiểu, Vận dụng) môn ${subjectName}.`}
              </p>
            </div>

            {/* Subject Control: Dropdown for Homeroom vs Fixed Badge for Subject Class */}
            {isHomeroom ? (
              <div className="modal-subject-filter-box">
                <span className="filter-box-label">Phân loại theo môn:</span>
                <div className="subject-select-container">
                  <select 
                    className="modal-subject-select"
                    value={selectedSubject}
                    onChange={(e) => {
                      setSelectedSubject(e.target.value);
                      setClassroomPage(1);
                      setAiPage(1);
                    }}
                  >
                    {subjectOptions.map(opt => (
                      <option key={opt.id} value={opt.id}>{opt.name}</option>
                    ))}
                  </select>
                  <ChevronDown size={14} className="subject-select-arrow" />
                </div>
              </div>
            ) : (
              <div className="modal-subject-fixed-pill">
                <span className="fixed-pill-label">Môn giảng dạy:</span>
                <span className="fixed-pill-name">{subjectName}</span>
              </div>
            )}
          </div>

          {/* Dual Radar Charts Row with Completion Counters (All Subjects or 3 Cognitive Criteria) */}
          <div className="radar-charts-grid">
            {/* Radar Card 1: Classroom Assignments */}
            <div className="radar-card">
              <div className="radar-card-header">
                <div className="radar-card-icon purple-bg">
                  <BookOpen size={18} color="#7C3AED" />
                </div>
                <div className="radar-header-info">
                  <div className="radar-title-badge-row">
                    <h3 className="radar-card-title">Bài tập trên lớp</h3>
                    <span className="stat-count-badge purple-stat">
                      {isAllSubjects 
                        ? `Tổng đã làm: ${classroomScores.completedCount}/${classroomScores.totalCount} bài`
                        : `Đã làm: ${classroomScores.completedCount}/${classroomScores.totalCount} bài`}
                    </span>
                  </div>
                  <span className="radar-card-subtitle">
                    {loadingAnalytics
                      ? 'Đang tải dữ liệu...'
                      : classroomScores.avgPercent !== null
                        ? `${classroomScores.avgPercent}% Điểm trung bình hoàn thành`
                        : 'Chưa có dữ liệu điểm hoàn thành'}
                  </span>
                </div>
              </div>

              <div className="radar-card-body">
                <DynamicRadarChart
                  size={270}
                  height={230}
                  values={isAllSubjects ? allSubjectClassroomRadarValues : singleSubjectClassroomCriteria}
                  fillColor="rgba(124, 58, 237, 0.2)"
                  strokeColor="#7C3AED"
                  labels={isAllSubjects ? allSubjectRadarLabels : ['Nhận biết', 'Thông hiểu', 'Vận dụng']}
                />

                <div className="radar-breakdown-list">
                  {isAllSubjects ? (
                    allSubjectBreakdownList.map((item, idx) => (
                      <div key={`class-subj-${idx}`} className="breakdown-item">
                        <span className={`dot ${item.classDot}`}></span>
                        <span className="breakdown-label">{item.name}</span>
                        <span className="breakdown-value">{formatScoreOutOfTen(item.classScore)}</span>
                      </div>
                    ))
                  ) : (
                    <>
                      <div className="breakdown-item">
                        <span className="dot dot-purple"></span>
                        <span className="breakdown-label">Nhận biết</span>
                        <span className="breakdown-value">{formatScoreOutOfTen(classroomScores.recognition)}</span>
                      </div>
                      <div className="breakdown-item">
                        <span className="dot dot-lavender"></span>
                        <span className="breakdown-label">Thông hiểu</span>
                        <span className="breakdown-value">{formatScoreOutOfTen(classroomScores.comprehension)}</span>
                      </div>
                      <div className="breakdown-item">
                        <span className="dot dot-violet"></span>
                        <span className="breakdown-label">Vận dụng</span>
                        <span className="breakdown-value">{formatScoreOutOfTen(classroomScores.application)}</span>
                      </div>
                    </>
                  )}
                </div>
              </div>
            </div>

            {/* Radar Card 2: AI-Generated Assignments */}
            <div className="radar-card">
              <div className="radar-card-header">
                <div className="radar-card-icon blue-bg">
                  <Sparkles size={18} color="#2563EB" />
                </div>
                <div className="radar-header-info">
                  <div className="radar-title-badge-row">
                    <h3 className="radar-card-title">Bài tập do AI tạo</h3>
                    <span className="stat-count-badge blue-stat">
                      {isAllSubjects 
                        ? `Tổng đã làm: ${aiScores.completedCount} bài tập AI`
                        : `Đã làm: ${aiScores.completedCount} bài tập AI`}
                    </span>
                  </div>
                  <span className="radar-card-subtitle">
                    {loadingAnalytics
                      ? 'Đang tải dữ liệu...'
                      : aiScores.avgPercent !== null
                        ? `${aiScores.avgPercent}% Điểm trung bình hoàn thành`
                        : 'Chưa có dữ liệu điểm hoàn thành'}
                  </span>
                </div>
              </div>

              <div className="radar-card-body">
                <DynamicRadarChart
                  size={270}
                  height={230}
                  values={isAllSubjects ? allSubjectAiRadarValues : singleSubjectAiCriteria}
                  fillColor="rgba(37, 99, 235, 0.18)"
                  strokeColor="#2563EB"
                  labels={isAllSubjects ? allSubjectRadarLabels : ['Nhận biết', 'Thông hiểu', 'Vận dụng']}
                />

                <div className="radar-breakdown-list">
                  {isAllSubjects ? (
                    allSubjectBreakdownList.map((item, idx) => (
                      <div key={`ai-subj-${idx}`} className="breakdown-item">
                        <span className={`dot ${item.aiDot}`}></span>
                        <span className="breakdown-label">{item.name}</span>
                        <span className="breakdown-value">{formatScoreOutOfTen(item.aiScore)}</span>
                      </div>
                    ))
                  ) : (
                    <>
                      <div className="breakdown-item">
                        <span className="dot dot-blue"></span>
                        <span className="breakdown-label">Nhận biết</span>
                        <span className="breakdown-value">{formatScoreOutOfTen(aiScores.recognition)}</span>
                      </div>
                      <div className="breakdown-item">
                        <span className="dot dot-sky"></span>
                        <span className="breakdown-label">Thông hiểu</span>
                        <span className="breakdown-value">{formatScoreOutOfTen(aiScores.comprehension)}</span>
                      </div>
                      <div className="breakdown-item">
                        <span className="dot dot-indigo"></span>
                        <span className="breakdown-label">Vận dụng</span>
                        <span className="breakdown-value">{formatScoreOutOfTen(aiScores.application)}</span>
                      </div>
                    </>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Section 1: Separate Table for Classroom Assignments */}
          <div className="academic-scores-card">
            <div className="scores-card-header">
              <div className="scores-header-left">
                <div className="section-title-with-icon">
                  <BookOpen size={18} color="#7C3AED" />
                  <h3 className="scores-card-title">Chi tiết điểm: Bài tập trên lớp</h3>
                  <span className="count-pill purple-pill">{visibleClassroomAssignments.length} bài</span>
                </div>
                <span className="scores-card-subtitle">
                  Theo dõi số lần làm bài và điểm số chi tiết của mỗi lần nộp bài trên lớp {isAllSubjects ? 'tổng hợp tất cả các môn' : `môn ${subjectName}`}
                </span>
              </div>
            </div>

            <div className="scores-table-wrapper">
              <table className="single-subject-table">
                <thead>
                  <tr>
                    <th>Tên bài tập trên lớp</th>
                    {isAllSubjects && <th>Môn học</th>}
                    <th>Số lần làm</th>
                    <th>Chi tiết điểm các lần làm</th>
                    <th>Điểm cao nhất</th>
                    <th>Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {pagedClassroomList.length > 0 ? (
                    pagedClassroomList.map((item) => (
                      <tr key={item.id} className="single-subject-row">
                        <td className="td-subject-name">
                          <strong>{item.title}</strong>
                        </td>
                        {isAllSubjects && (
                          <td>
                            <span 
                              className="td-subject-badge"
                              style={{ backgroundColor: `${item.badgeColor}18`, color: item.badgeColor, borderColor: `${item.badgeColor}35` }}
                            >
                              {item.subjectName}
                            </span>
                          </td>
                        )}
                        <td>
                          <span className="attempt-count-badge purple-badge">
                            {item.attemptsCount} lần làm
                          </span>
                        </td>
                        <td>
                          <div className="attempts-score-pills">
                            {item.attemptsDetails.length > 0 ? item.attemptsDetails.map((att) => (
                              <span key={att.attempt} className="attempt-detail-pill" title={`Nộp lúc: ${att.submittedAt}`}>
                                Lần {att.attempt}: <strong>{att.score.toFixed(1)}</strong>
                              </span>
                            )) : <span className="attempt-detail-pill">Chưa có điểm</span>}
                          </div>
                        </td>
                        <td>
                          <span className="score-pill pill-purple">
                            {item.bestScore === null ? '--' : item.bestScore.toFixed(1)}
                          </span>
                        </td>
                        <td>
                          <span className="status-badge badge-good">
                            <CheckCheck size={14} className="status-icon" />
                            <span>{item.status}</span>
                          </span>
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={isAllSubjects ? 6 : 5} className="empty-table-cell">
                        Chưa có dữ liệu bài tập trên lớp cho môn học này.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            {/* Pagination Controls for Classroom Assignments */}
            {visibleClassroomAssignments.length > 0 && (
              <div className="card-table-pagination">
                <span className="pagination-text">
                  Hiển thị {(classroomPage - 1) * itemsPerPage + 1} - {Math.min(classroomPage * itemsPerPage, visibleClassroomAssignments.length)} trong số {visibleClassroomAssignments.length} bài
                </span>
                <div className="pagination-action-btns">
                  <button
                    type="button"
                    className="btn-page-step"
                    disabled={classroomPage === 1}
                    onClick={() => setClassroomPage(prev => Math.max(1, prev - 1))}
                    title="Trang trước"
                  >
                    <ChevronLeft size={15} />
                  </button>
                  {Array.from({ length: totalClassroomPages }, (_, i) => i + 1).map((p) => (
                    <button
                      key={p}
                      type="button"
                      className={`btn-page-idx ${classroomPage === p ? 'active' : ''}`}
                      onClick={() => setClassroomPage(p)}
                    >
                      {p}
                    </button>
                  ))}
                  <button
                    type="button"
                    className="btn-page-step"
                    disabled={classroomPage === totalClassroomPages}
                    onClick={() => setClassroomPage(prev => Math.min(totalClassroomPages, prev + 1))}
                    title="Trang sau"
                  >
                    <ChevronRight size={15} />
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Section 2: Separate Table for AI-Generated Assignments */}
          <div className="academic-scores-card">
            <div className="scores-card-header">
              <div className="scores-header-left">
                <div className="section-title-with-icon">
                  <Sparkles size={18} color="#2563EB" />
                  <h3 className="scores-card-title">Chi tiết điểm: Bài tập do AI tạo</h3>
                  <span className="count-pill blue-pill">{visibleAiAssignments.length} bài</span>
                </div>
                <span className="scores-card-subtitle">
                  Theo dõi số lần làm bài và điểm số chi tiết của các bài tập tự luyện do AI tạo {isAllSubjects ? 'tổng hợp tất cả các môn' : `môn ${subjectName}`}
                </span>
              </div>
            </div>

            <div className="scores-table-wrapper">
              <table className="single-subject-table">
                <thead>
                  <tr>
                    <th>Tên bài tập AI</th>
                    {isAllSubjects && <th>Môn học</th>}
                    <th>Số lần làm</th>
                    <th>Chi tiết điểm các lần làm</th>
                    <th>Điểm cao nhất</th>
                    <th>Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {pagedAiList.length > 0 ? (
                    pagedAiList.map((item) => (
                      <tr key={item.id} className="single-subject-row">
                        <td className="td-subject-name">
                          <strong>{item.title}</strong>
                        </td>
                        {isAllSubjects && (
                          <td>
                            <span 
                              className="td-subject-badge"
                              style={{ backgroundColor: `${item.badgeColor}18`, color: item.badgeColor, borderColor: `${item.badgeColor}35` }}
                            >
                              {item.subjectName}
                            </span>
                          </td>
                        )}
                        <td>
                          <span className="attempt-count-badge blue-badge">
                            {item.attemptsCount} lần làm
                          </span>
                        </td>
                        <td>
                          <div className="attempts-score-pills">
                            {item.attemptsDetails.length > 0 ? item.attemptsDetails.map((att) => (
                              <span key={att.attempt} className="attempt-detail-pill" title={`Nộp lúc: ${att.submittedAt}`}>
                                Lần {att.attempt}: <strong>{att.score.toFixed(1)}</strong>
                              </span>
                            )) : <span className="attempt-detail-pill">Chưa có điểm</span>}
                          </div>
                        </td>
                        <td>
                          <span className="score-pill pill-blue">
                            {item.bestScore === null ? '--' : item.bestScore.toFixed(1)}
                          </span>
                        </td>
                        <td>
                          <span className="status-badge badge-good">
                            <CheckCheck size={14} className="status-icon" />
                            <span>{item.status}</span>
                          </span>
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={isAllSubjects ? 6 : 5} className="empty-table-cell">
                        Chưa có dữ liệu bài tập AI cho môn học này.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            {/* Pagination Controls for AI Assignments */}
            {visibleAiAssignments.length > 0 && (
              <div className="card-table-pagination">
                <span className="pagination-text">
                  Hiển thị {(aiPage - 1) * itemsPerPage + 1} - {Math.min(aiPage * itemsPerPage, visibleAiAssignments.length)} trong số {visibleAiAssignments.length} bài
                </span>
                <div className="pagination-action-btns">
                  <button
                    type="button"
                    className="btn-page-step"
                    disabled={aiPage === 1}
                    onClick={() => setAiPage(prev => Math.max(1, prev - 1))}
                    title="Trang trước"
                  >
                    <ChevronLeft size={15} />
                  </button>
                  {Array.from({ length: totalAiPages }, (_, i) => i + 1).map((p) => (
                    <button
                      key={p}
                      type="button"
                      className={`btn-page-idx ${aiPage === p ? 'active' : ''}`}
                      onClick={() => setAiPage(p)}
                    >
                      {p}
                    </button>
                  ))}
                  <button
                    type="button"
                    className="btn-page-step"
                    disabled={aiPage === totalAiPages}
                    onClick={() => setAiPage(prev => Math.min(totalAiPages, prev + 1))}
                    title="Trang sau"
                  >
                    <ChevronRight size={15} />
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Section 3: Subject Final Academic Scores Summary Table */}
          <div className="academic-scores-card">
            <div className="scores-card-header">
              <div className="scores-header-left">
                <div className="section-title-with-icon">
                  <CheckCircle2 size={18} color="#059669" />
                  <h3 className="scores-card-title">Bảng điểm trung bình môn học</h3>
                </div>
                <span className="scores-card-subtitle">
                  {isHomeroom 
                    ? `Học kỳ 1 • Khối 12 • ${className} • Tổng cộng ${filteredAndSortedSubjectScores.length} môn học`
                    : `Học kỳ 1 • ${classInfo?.gradeText || 'Khối 12'} • ${className} • Môn ${subjectName}`}
                </span>
              </div>

              {/* Sorting, Rating Filter & Export Controls */}
              <div className="scores-header-controls">
                {isHomeroom && (
                  <>
                    {/* Rating Filter */}
                    <div className="score-control-item">
                      <Filter size={14} className="control-icon" />
                      <select 
                        className="score-filter-select"
                        value={scoreRatingFilter}
                        onChange={(e) => setScoreRatingFilter(e.target.value)}
                      >
                        <option value="all">Tất cả xếp loại</option>
                        <option value="excellent">Đạt chuẩn giỏi</option>
                        <option value="good">Đạt chuẩn khá</option>
                      </select>
                      <ChevronDown size={13} className="control-arrow" />
                    </div>

                    {/* Score Sorting */}
                    <div className="score-control-item sort-control">
                      <ArrowUpDown size={14} className="control-icon" />
                      <select 
                        className="score-filter-select"
                        value={scoreSortOrder}
                        onChange={(e) => setScoreSortOrder(e.target.value)}
                      >
                        <option value="desc">Điểm tổng kết: Cao đến thấp</option>
                        <option value="asc">Điểm tổng kết: Thấp đến cao</option>
                        <option value="default">Thứ tự môn học mặc định</option>
                      </select>
                      <ChevronDown size={13} className="control-arrow" />
                    </div>
                  </>
                )}

                {/* Export / Print Transcript Button */}
                <button
                  type="button"
                  className="btn-print-transcript"
                  onClick={() => setShowPrintModal(true)}
                  title="In phiếu điểm học kỳ A4"
                >
                  <Printer size={14} />
                  <span>Xuất bảng điểm</span>
                </button>
              </div>
            </div>

            <div className="scores-table-wrapper">
              <table className="single-subject-table detail-grades-table">
                <thead>
                  <tr>
                    <th className="th-main-subj">Môn học</th>
                    <th>Bài tập trên lớp</th>
                    <th>Điểm TB trên lớp</th>
                    <th>Bài tập AI</th>
                    <th>Điểm TB AI</th>
                    <th>Điểm trung bình chung</th>
                    <th>Đánh giá</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredAndSortedSubjectScores.length > 0 ? (
                    filteredAndSortedSubjectScores.map((row) => (
                      <tr key={row.id} className="single-subject-row">
                        <td className="td-subject-name">
                          <strong>{row.name}</strong>
                        </td>
                        <td>
                          <span className="attempt-count-badge purple-badge">
                            {row.classroomCompleted}/{row.classroomTotal} bài
                          </span>
                        </td>
                        <td>
                          <span className="score-pill pill-purple">
                            {row.classroomAvg !== null ? row.classroomAvg.toFixed(1) : '--'}
                          </span>
                        </td>
                        <td>
                          <span className="attempt-count-badge blue-badge">
                            {row.aiCompleted} bài
                          </span>
                        </td>
                        <td>
                          <span className="score-pill pill-blue-score">
                            {row.aiAvg !== null ? row.aiAvg.toFixed(1) : '--'}
                          </span>
                        </td>
                        <td>
                          <span className="score-pill pill-purple bold-score">
                            {row.overallAvg !== null ? row.overallAvg.toFixed(1) : '--'}
                          </span>
                        </td>
                        <td>
                          <span className={`status-badge ${row.ratingCode === 'excellent' ? 'badge-good' : 'badge-fair'}`}>
                            <CheckCircle2 size={13} className="status-icon" />
                            <span>{row.rating}</span>
                          </span>
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={7} className="empty-table-cell">
                        Chưa có dữ liệu điểm trung bình môn học.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      {/* Printable A4 Student Semester Transcript Modal */}
      {showPrintModal && (
        <StudentTranscriptPrintModal
          isOpen={showPrintModal}
          onClose={() => setShowPrintModal(false)}
          student={student}
          classInfo={classInfo}
        />
      )}
    </div>
  );
}
