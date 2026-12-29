import { useEffect, useMemo, useState } from 'react'
import { Eye, EyeOff, Lock, Pencil, Plus, RefreshCw, Search, ShieldCheck, Trash2, UserRound, Users, X } from 'lucide-react'
import { api, errorMessage, imageUrl } from '../../services/api'
import { useAuth } from '../../context/AuthContext'

const emptyForm = { hoTen: '', email: '', matKhau: '', soDienThoai: '', diaChi: '', vaiTro: 'khachHang', trangThai: 1 }

export default function UserManagement() {
  const { user: currentUser } = useAuth()
  const [users, setUsers] = useState([])
  const [query, setQuery] = useState('')
  const [role, setRole] = useState('')
  const [status, setStatus] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [form, setForm] = useState(emptyForm)
  const [showPassword, setShowPassword] = useState(false)
  const [saving, setSaving] = useState(false)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await api.get('/api/auth/admin/nguoi-dung')
      setUsers(data)
    } catch (err) { setError(errorMessage(err)) } finally { setLoading(false) }
  }
  useEffect(() => { load() }, [])
  const notify = (message) => { setToast(message); window.setTimeout(() => setToast(''), 4000) }
  const stats = useMemo(() => ({
    all: users.length,
    customers: users.filter(user => user.vaiTro === 'khachHang').length,
    admins: users.filter(user => user.vaiTro === 'quanTriVien').length,
    locked: users.filter(user => Number(user.trangThai) === 0).length,
  }), [users])
  const visible = users.filter(user =>
    (!role || user.vaiTro === role) &&
    (!status || String(Number(user.trangThai)) === status) &&
    `${user.hoTen || ''} ${user.email || ''} ${user.soDienThoai || ''}`.toLowerCase().includes(query.trim().toLowerCase())
  )
  const openCreate = () => { setEditing(null); setForm({ ...emptyForm }); setShowPassword(false); setError(''); setFormOpen(true) }
  const openEdit = (user) => {
    setEditing(user)
    setForm({ ...emptyForm, ...user, matKhau: '', trangThai: Number(user.trangThai) })
    setShowPassword(false)
    setError('')
    setFormOpen(true)
  }
  const save = async (event) => {
    event.preventDefault(); setSaving(true); setError('')
    const payload = { ...form, trangThai: Number(form.trangThai), soDienThoai: form.soDienThoai || null, diaChi: form.diaChi || null }
    try {
      let response
      if (editing) {
        delete payload.email
        delete payload.matKhau
        if (form.matKhau.trim()) payload.matKhauMoi = form.matKhau
        response = await api.put(`/api/auth/admin/nguoi-dung/${editing.id}`, payload)
      } else response = await api.post('/api/auth/admin/nguoi-dung', payload)
      setFormOpen(false); notify(response.data.thongBao || (editing ? 'Đã cập nhật tài khoản.' : 'Đã tạo tài khoản.')); await load()
    } catch (err) { setError(errorMessage(err)) } finally { setSaving(false) }
  }
  const toggle = async (user) => {
    setBusy(user.id); setError('')
    const trangThai = Number(user.trangThai) === 1 ? 0 : 1
    try {
      await api.put(`/api/auth/admin/nguoi-dung/${user.id}/trang-thai`, { trangThai })
      setUsers(previous => previous.map(item => item.id === user.id ? { ...item, trangThai } : item))
      notify(trangThai ? 'Đã mở khóa tài khoản.' : 'Đã khóa tài khoản.')
    } catch (err) { setError(errorMessage(err)) } finally { setBusy(null) }
  }
  const remove = async () => {
    if (!deleting) return
    setBusy(deleting.id); setError('')
    try {
      const { data } = await api.delete(`/api/auth/admin/nguoi-dung/${deleting.id}`)
      setDeleting(null); notify(data.thongBao || 'Đã xóa tài khoản.'); await load()
    } catch (err) { setDeleting(null); setError(errorMessage(err)) } finally { setBusy(null) }
  }

  return <div className="users-page">
    {toast && <div className="users-toast"><ShieldCheck size={17}/>{toast}<button onClick={() => setToast('')} aria-label="Đóng"><X size={15}/></button></div>}
    <div className="users-kpis">
      <Kpi color="sky" title="Tổng tài khoản" value={stats.all} icon={<Users/>}/>
      <Kpi color="emerald" title="Khách hàng" value={stats.customers} icon={<UserRound/>}/>
      <Kpi color="purple" title="Quản trị viên" value={stats.admins} icon={<ShieldCheck/>}/>
      <Kpi color="rose" title="Đang bị khóa" value={stats.locked} icon={<Lock/>}/>
    </div>
    {error && <div className="alert error">{error}<button className="alert-close" onClick={() => setError('')}><X size={15}/></button></div>}
    <div className="users-toolbar">
      <label className="search"><Search size={17}/><input placeholder="Tìm tên, email hoặc số điện thoại..." value={query} onChange={event => setQuery(event.target.value)}/></label>
      <div className="users-role-filters">{[['', 'Tất cả'], ['khachHang', 'Khách hàng'], ['quanTriVien', 'Quản trị viên']].map(([value, label]) => <button key={value || 'all'} className={role === value ? 'active' : ''} onClick={() => setRole(value)}>{label}</button>)}</div>
      <select value={status} onChange={event => setStatus(event.target.value)}><option value="">Tất cả trạng thái</option><option value="1">Đang hoạt động</option><option value="0">Đã khóa</option></select>
      <button className="button primary" onClick={openCreate}><Plus size={16}/> Thêm tài khoản</button>
      <button className="button secondary users-refresh" onClick={load} disabled={loading}><RefreshCw size={15} className={loading ? 'spin' : ''}/> Làm mới</button>
    </div>
    <div className="panel table-wrap users-table-wrap"><table className="data-table users-table"><thead><tr><th>Người dùng</th><th>Liên hệ & địa chỉ</th><th>Vai trò</th><th>Đơn hàng</th><th>Trạng thái</th><th>Ngày tạo</th><th>Thao tác</th></tr></thead>
      <tbody>{visible.map(user => <tr key={user.id}>
        <td><div className="table-user"><div className="user-bubble"><UserRound size={17}/>{user.anhDaiDien && <img src={imageUrl(user.anhDaiDien)} alt="" onError={event => { event.currentTarget.style.display = 'none' }}/>}</div><div><b>{user.hoTen}</b><small>{user.email}</small></div></div></td>
        <td><span>{user.soDienThoai || 'Chưa cập nhật'}</span><small className="table-subline users-address" title={user.diaChi || ''}>{user.diaChi || 'Chưa cập nhật'}</small></td>
        <td><span className={`user-role-badge ${user.vaiTro === 'quanTriVien' ? 'admin' : 'customer'}`}>{user.vaiTro === 'quanTriVien' ? 'Quản trị viên' : 'Khách hàng'}</span></td>
        <td><b>{Number(user.soDonHang || 0)}</b> đơn</td>
        <td><button role="switch" aria-checked={Number(user.trangThai) === 1} aria-label={`${Number(user.trangThai) === 1 ? 'Khóa' : 'Mở khóa'} ${user.hoTen}`} className={`toggle-switch ${Number(user.trangThai) === 1 ? 'enabled' : ''}`} disabled={busy === user.id || user.id === currentUser?.id} title={user.id === currentUser?.id ? 'Không thể tự khóa tài khoản quản trị' : ''} onClick={() => toggle(user)}><i/></button><small className="table-subline">{Number(user.trangThai) === 1 ? 'Hoạt động' : 'Bị khóa'}</small></td>
        <td>{user.ngayTao ? new Date(user.ngayTao).toLocaleDateString('vi-VN') : '—'}</td>
        <td><div className="table-actions"><button className="product-action edit" title="Sửa tài khoản" onClick={() => openEdit(user)}><Pencil size={16}/></button><button className="product-action delete" title="Xóa tài khoản" disabled={busy === user.id || user.id === currentUser?.id} onClick={() => setDeleting(user)}><Trash2 size={16}/></button></div></td>
      </tr>)}</tbody></table>{loading ? <div className="empty">Đang tải danh sách tài khoản…</div> : !visible.length && <div className="empty">Không tìm thấy người dùng phù hợp.</div>}</div>
    {formOpen && <div className="modal-backdrop" onMouseDown={event => event.target === event.currentTarget && !saving && setFormOpen(false)}><form className="modal panel user-modal" autoComplete="off" onSubmit={save}>
      <button type="button" className="modal-close" onClick={() => setFormOpen(false)}><X/></button><span className="eyebrow">TÀI KHOẢN & PHÂN QUYỀN</span><h2>{editing ? 'Sửa thông tin tài khoản' : 'Thêm tài khoản mới'}</h2>
      <FormField label="Họ và tên" required value={form.hoTen} onChange={event => setForm({ ...form, hoTen: event.target.value })}/>
      <FormField label="Email" type="email" required disabled={Boolean(editing)} value={form.email} onChange={event => setForm({ ...form, email: event.target.value })}/>
      <label className="field"><span>{editing ? 'Mật khẩu mới (để trống nếu không đổi)' : 'Mật khẩu'}</span><div className="user-password-wrap"><input type={showPassword ? 'text' : 'password'} autoComplete="new-password" required={!editing} minLength={6} value={form.matKhau} onChange={event => setForm({ ...form, matKhau: event.target.value })}/><button type="button" className="user-password-toggle" onClick={() => setShowPassword(value => !value)} aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'} title={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}>{showPassword ? <EyeOff size={16}/> : <Eye size={16}/>}</button></div></label>
      <div className="field-row"><FormField label="Số điện thoại" value={form.soDienThoai || ''} onChange={event => setForm({ ...form, soDienThoai: event.target.value })}/><label className="field"><span>Vai trò</span><select value={form.vaiTro} onChange={event => setForm({ ...form, vaiTro: event.target.value })}><option value="khachHang">Khách hàng</option><option value="quanTriVien">Quản trị viên</option></select></label></div>
      <label className="field"><span>Địa chỉ</span><textarea rows="2" value={form.diaChi || ''} onChange={event => setForm({ ...form, diaChi: event.target.value })}/></label>
      <label className="checkbox-field"><input type="checkbox" checked={Number(form.trangThai) === 1} onChange={event => setForm({ ...form, trangThai: event.target.checked ? 1 : 0 })}/> Tài khoản đang hoạt động</label>
      {error && <div className="alert error">{error}</div>}<div className="modal-actions"><button type="button" className="button secondary" onClick={() => setFormOpen(false)}>Hủy</button><button className="button primary" disabled={saving}>{saving ? 'Đang lưu…' : editing ? 'Lưu thay đổi' : 'Tạo tài khoản'}</button></div>
    </form></div>}
    {deleting && <div className="modal-backdrop" onMouseDown={event => event.target === event.currentTarget && setDeleting(null)}><div className="modal panel delete-modal" onClick={event => event.stopPropagation()}><div className="delete-modal-icon"><Trash2/></div><h2>Xóa tài khoản?</h2><p>Bạn sắp xóa tài khoản <b>{deleting.hoTen}</b> ({deleting.email}).</p><p>Nếu tài khoản đã có đơn hàng, hệ thống sẽ từ chối xóa. Hãy khóa tài khoản để giữ lại lịch sử đơn hàng.</p><div className="modal-actions"><button className="button secondary" onClick={() => setDeleting(null)}>Hủy</button><button className="button delete-confirm" disabled={busy === deleting.id} onClick={remove}>{busy === deleting.id ? 'Đang xóa…' : 'Xóa tài khoản'}</button></div></div></div>}
  </div>
}

function Kpi({ color, title, value, icon }) { return <article className={`users-kpi-card ${color}`}><span>{title}</span><b>{value}</b>{icon}</article> }
function FormField({ label, ...props }) { return <label className="field"><span>{label}</span><input {...props}/></label> }
