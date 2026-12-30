import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, RefreshCw, ShieldCheck, X } from 'lucide-react'
import { api, errorMessage } from '../../services/api'

const money = value => new Intl.NumberFormat('vi-VN').format(Number(value || 0)) + ' ₫'
const dateLabel = value => value ? new Date(value).toLocaleString('vi-VN') : '—'

export default function SepayReconcile() {
  const [records, setRecords] = useState([])
  const [codes, setCodes] = useState({})
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [confirm, setConfirm] = useState(null)

  const load = async () => {
    setLoading(true); setError('')
    try { const { data } = await api.get('/api/don-hang/admin/sepay/chua-khop'); setRecords(data) }
    catch (err) { setError(errorMessage(err)) }
    finally { setLoading(false) }
  }
  useEffect(() => { load() }, [])
  const notify = message => { setToast(message); window.setTimeout(() => setToast(''), 6000) }

  const ask = (event, record) => {
    event.preventDefault()
    const code = (codes[record.id] || '').trim().toUpperCase()
    if (code) setConfirm({ record, code })
  }
  const assign = async () => {
    setBusy(true); setError('')
    try {
      const { data } = await api.put(`/api/don-hang/admin/sepay/${encodeURIComponent(confirm.record.id)}/gan`, { maDonHang: confirm.code })
      setRecords(previous => previous.filter(item => item.id !== confirm.record.id))
      notify(data.thongBao || 'Đã gán giao dịch vào đơn hàng')
    } catch (err) { await load(); setError(errorMessage(err)) }
    finally { setConfirm(null); setBusy(false) }
  }

  return <div className="users-page">
    {toast && <div className="users-toast" role="status"><ShieldCheck size={17}/>{toast}<button onClick={() => setToast('')} aria-label="Đóng"><X size={15}/></button></div>}
    <div className="alert info">Đơn chưa nhận được tiền vẫn tự hủy sau 30 phút, nên hãy gán sớm. Chuyển khoản không ghi mã đơn hoặc ghi sai quá nhiều sẽ không hiện ở đây. Khi đó hãy kiểm tra trên my.sepay.vn rồi đánh dấu đã thanh toán trong <Link to="/admin/orders" className="underline">Quản lý đơn hàng</Link>.</div>
    {error && <div className="alert error" role="alert">{error}<button className="alert-close" onClick={() => setError('')} aria-label="Đóng"><X size={15}/></button></div>}
    <div className="users-toolbar justify-end"><button className="button secondary users-refresh" onClick={load} disabled={loading}><RefreshCw size={15} className={loading ? 'ai-history-spin' : ''}/> Làm mới</button></div>
    {loading ? <div className="empty">Đang tải giao dịch chưa khớp…</div> : records.length ? <div className="panel table-wrap users-table-wrap"><table className="data-table"><thead><tr><th>Ghi nhận lúc</th><th>Số tiền</th><th>Nội dung</th><th>Mã tham chiếu</th><th>Gán vào đơn</th></tr></thead>
      <tbody>{records.map(record => <tr key={record.id}>
        <td>{dateLabel(record.ngayNhan)}</td>
        <td><b>{money(record.soTien)}</b></td>
        <td><div className="min-w-[120px] max-w-xs whitespace-normal break-words">{record.noiDung || '—'}</div></td>
        <td>{record.maThamChieu || '—'}</td>
        <td><form className="flex w-40 flex-col gap-2" onSubmit={event => ask(event, record)}><input className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs uppercase dark:border-slate-600" aria-label={`Mã đơn cho giao dịch ${money(record.soTien)}, nội dung ${record.noiDung || 'trống'}`} placeholder="Mã đơn (DH…)" maxLength={30} value={codes[record.id] || ''} onChange={event => setCodes({ ...codes, [record.id]: event.target.value })}/><button className="button primary" disabled={busy || !(codes[record.id] || '').trim()}>Gán</button></form></td>
      </tr>)}</tbody></table></div> : !error && <div className="empty panel">Không có giao dịch nào cần đối soát.</div>}
    {confirm && <div className="modal-backdrop" onMouseDown={event => event.target === event.currentTarget && !busy && setConfirm(null)}><div className="modal panel ai-history-confirm" role="dialog" aria-modal="true" aria-labelledby="sepay-confirm-title"><div className="ai-history-delete-icon"><AlertTriangle/></div><h2 id="sepay-confirm-title">Gán giao dịch vào đơn?</h2><p>Bạn sẽ gán <b>{money(confirm.record.soTien)}</b> vào đơn <b>{confirm.code}</b>. Thao tác này không thể hoàn tác.</p><div className="modal-actions"><button className="button secondary" onClick={() => setConfirm(null)} disabled={busy}>Hủy</button><button className="button primary" onClick={assign} disabled={busy}>{busy ? 'Đang gán…' : 'Xác nhận gán'}</button></div></div></div>}
  </div>
}
