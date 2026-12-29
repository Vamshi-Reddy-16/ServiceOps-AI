SELECT
  t.id AS technician_id,
  t.full_name AS technician_name,
  rv.id AS visit_id,
  c.full_name AS customer_name,
  rv.appliance_type,
  rv.appliance_problem,
  s.service_date,
  s.starts_at,
  s.ends_at
FROM final_schedule_allocations a
JOIN technician_time_slots s ON s.id = a.slot_id
JOIN technicians t ON t.id = s.technician_id
JOIN repair_visits rv ON rv.id = a.visit_id
JOIN customers c ON c.id = rv.customer_id
WHERE a.status = 'active'
  AND s.service_date = COALESCE(NULLIF(current_setting('app.target_service_date', true), '')::date, CURRENT_DATE + 1)
ORDER BY t.id, s.starts_at;

