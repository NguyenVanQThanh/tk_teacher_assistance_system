// File Name: StudentDashboard.jsx
// Description: Student Dashboard featuring interactive study schedule synchronization, categorized pending assignments, flexible right container switching between daily schedule and detailed pending assignments, and full-screen cognitive radar modal.
// Created At: 2026-09-07
// Created By: Tam Khang
// Updated At: 2026-12-15
// Updated By: Tam Khang

import React, { useState, useEffect } from 'react';
import PendingStudentAssignmentsCard from '../../components/student/PendingStudentAssignmentsCard';
import StudentScheduleCard from '../../components/student/StudentScheduleCard';
import StudentRadarCard from '../../components/student/StudentRadarCard';
import TeacherFeedbackNoteCard from '../../components/student/TeacherFeedbackNoteCard';
import StudentScheduleDetailCard from '../../components/student/StudentScheduleDetailCard';
import StudentPendingAssignmentsDetailCard from '../../components/student/StudentPendingAssignmentsDetailCard';
import StudentSubjectRadarModal from '../../components/student/StudentSubjectRadarModal';
import { studentApi } from '../../services/api';
import './StudentDashboard.css';

export default function StudentDashboard() {
  // Selected calendar date synchronized with real system date
  const [selectedDate, setSelectedDate] = useState(() => {
    const now = new Date();
    return {
      day: now.getDate(),
      month: now.getMonth() + 1,
      year: now.getFullYear()
    };
  });
  
  // Flexible right container active view: 'schedule' | 'assignments'
  const [activeRightPanel, setActiveRightPanel] = useState('schedule');

  // Currently selected subject for detailed radar analysis
  const [selectedSubject, setSelectedSubject] = useState('Toán Học');
  
  // State to open full-screen dialog modal for Image 3
  const [isRadarModalOpen, setIsRadarModalOpen] = useState(false);

  // Backend dashboard data
  const [dashboardData, setDashboardData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    async function loadDashboard() {
      try {
        setLoading(true);
        const data = await studentApi.getDashboard();
        if (isMounted) setDashboardData(data);
      } catch (err) {
        console.error('Failed to load student dashboard:', err);
      } finally {
        if (isMounted) setLoading(false);
      }
    }
    loadDashboard();
    return () => { isMounted = false; };
  }, []);

  // Triggered when a calendar day is clicked in StudentScheduleCard
  const handleSelectDate = (dateObj) => {
    setSelectedDate(dateObj);
    setActiveRightPanel('schedule');
  };

  // Triggered when a subject is clicked on either radar chart -> Opens Fullscreen Dialog matching Image 3
  const handleSelectSubject = (subjectName) => {
    setSelectedSubject(subjectName);
    setIsRadarModalOpen(true);
  };

  const RADAR_AXES = [
    ['toán'],
    ['vật lý', 'vật lí'],
    ['hóa học', 'hoá học'],
    ['tiếng anh', 'anh'],
    ['lịch sử'],
    ['tin học'],
  ];

  const mapRadarScores = (list) => {
    if (!Array.isArray(list) || list.length === 0) return [0, 0, 0, 0, 0, 0];
    return RADAR_AXES.map((aliases) => {
      const match = list.find((item) => {
        const name = (item.subject_name || '').toLowerCase();
        return aliases.some((alias) => name.includes(alias));
      });
      return match && typeof match.score === 'number' ? match.score : 0;
    });
  };

  const classroomRadarScores = mapRadarScores(dashboardData?.radar_competency);
  const aiRadarScores = mapRadarScores(dashboardData?.ai_radar_competency);

  const feedback1 = dashboardData?.qualitative_feedback?.[0] || {
    title: 'Nhận xét của giáo viên',
    quote: 'Chưa có nhận xét nào từ giáo viên.',
    author_name: 'Hệ thống',
    author_initial: 'G'
  };

  const feedback2 = dashboardData?.qualitative_feedback?.[1] || {
    title: 'Góp ý cải thiện',
    quote: 'Hoàn thành bài tập để nhận phản hồi chi tiết từ giáo viên.',
    author_name: 'Hệ thống',
    author_initial: 'G'
  };

  return (
    <div className="student-dashboard-page">
      <div className="student-dashboard-grid-layout">
        {/* Main 2-Column Matrix (6 Cards) */}
        <div className="student-dashboard-main-columns">
          {/* Row 1: Homework checklist (Categorized) & Monthly Calendar */}
          <PendingStudentAssignmentsCard 
            isActive={activeRightPanel === 'assignments'}
            onClickCard={() => setActiveRightPanel('assignments')}
            assignments={dashboardData?.upcoming_assignments}
          />
          <StudentScheduleCard 
            selectedDate={selectedDate}
            onSelectDate={handleSelectDate}
            isActive={activeRightPanel === 'schedule'}
            onClickCard={() => setActiveRightPanel('schedule')}
            assignments={dashboardData?.upcoming_assignments}
          />

          {/* Row 2: Bài tập trên lớp (Interactive Radar - Click to open full dialog modal) */}
          <StudentRadarCard 
            title="Bài tập trên lớp"
            totalLabel={`Tổng: ${dashboardData?.metrics?.classroom_completed_count ?? 0}`}
            scores={classroomRadarScores}
            selectedSubject={selectedSubject}
            onSelectSubject={handleSelectSubject}
          />
          <TeacherFeedbackNoteCard
            title={feedback1.title}
            quote={feedback1.quote}
            authorName={feedback1.author_name}
            authorInitial={feedback1.author_initial}
            authorBg="#EDE9FE"
            authorColor="#7C3AED"
          />

          {/* Row 3: Bài tập tạo sinh (Interactive Radar - Click to open full dialog modal) */}
          <StudentRadarCard 
            title="Bài tập tạo sinh"
            totalLabel={`Tổng: ${dashboardData?.metrics?.ai_completed_count ?? 0}`}
            scores={aiRadarScores}
            selectedSubject={selectedSubject}
            onSelectSubject={handleSelectSubject}
          />
          <TeacherFeedbackNoteCard
            title={feedback2.title}
            quote={feedback2.quote}
            authorName={feedback2.author_name}
            authorInitial={feedback2.author_initial}
            authorBg="#EDE9FE"
            authorColor="#7C3AED"
          />
        </div>

        {/* Right Column: Flexible container switching between Schedule and Assignments details */}
        <div className="student-dashboard-right-panel">
          {activeRightPanel === 'schedule' ? (
            <div className="right-panel-content-body">
              <StudentScheduleDetailCard 
                selectedDate={selectedDate}
                weeklySchedule={dashboardData?.weekly_schedule}
                upcomingAssignments={dashboardData?.upcoming_assignments}
              />
            </div>
          ) : (
            <div className="right-panel-content-body">
              <StudentPendingAssignmentsDetailCard 
                onSwitchToSchedule={() => setActiveRightPanel('schedule')}
                assignments={dashboardData?.upcoming_assignments}
              />
            </div>
          )}
        </div>
      </div>

      {/* Fullscreen Dialog Modal for Subject Radar matching Image 3 */}
      <StudentSubjectRadarModal
        isOpen={isRadarModalOpen}
        subjectName={selectedSubject}
        onClose={() => setIsRadarModalOpen(false)}
      />
    </div>
  );
}
