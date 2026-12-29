import { useEffect, useMemo, useState } from 'react'
import { Clock, Flower2, Image as ImageIcon, RefreshCw, Trash2, User, X } from 'lucide-react'
import { api, errorMessage, imageUrl } from '../../services/api'

const flowers = [
  ['', 'Tất cả'], ['hoaHong', 'Hoa Hồng'], ['huongDuong', 'Hoa Hướng Dương'],
  ['tulip', 'Hoa Tulip'], ['cucHoaMi', 'Hoa Cúc Họa Mi'], ['boCongAnh', 'Hoa Bồ Công Anh'],
]
const flowerName = key => flowers.find(([value]) => value === key)?.[1] || key || 'Chưa xác định'
const confidenceOf = item => {
  const value = Number(item.doTinCay || 0)
  return value <= 1 ? value * 100 : value
}
const dateLabel = value => {
  if (!value) return 'Không rõ thời gian'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Không rõ thời gian'
  return `${date.toLocaleDateString('vi-VN')} • ${date.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit', hour12: false })}`
}

export default function AiHistory() {
  const [records, setRecords] = useState([])
  const [filter, setFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [confirm, setConfirm] = useState(null)
  const [image, setImage] = useState(null)

  const load = async () => {
    setLoading(true); setError('')
    try { const { data } = await api.get('/api/hoa/admin/lich-su-nhan-dien'); setRecords(data) }
    catch (err) { setError(errorMessage(err)) }
    finally { setLoading(false) }
  }
  useEffect(() => { load() }, [])
  const counts = useMemo(() => records.reduce((acc, item) => {
    acc[''] += 1
    if (Object.hasOwn(acc, item.nhanDuDoan)) acc[item.nhanDuDoan] += 1
    return acc
  }, Object.fromEntries(flowers.map(([key]) => [key, 0]))), [records])
  const visible = records.filter(item => !filter || item.nhanDuDoan === filter)
  const notify = message => { setToast(message); window.setTimeout(() => setToast(''), 3500) }

  const remove = async () => {
    if (!confirm) return
    setBusy(true); setError('')
    try {
      if (confirm.all) {
        const { data } = await api.delete('/api/hoa/admin/lich-su-nhan-dien')
        setRecords([]); setFilter(''); notify(data.thongBao || 'Đã xóa toàn bộ lịch sử nhận diện AI')
      } else {
        const { data } = await api.delete(`/api/hoa/admin/lich-su-nhan-dien/${confirm.record.id}`)
        setRecords(previous => previous.filter(item => item.id !== confirm.record.id))
        notify(data.thongBao || 'Đã xóa bản ghi lịch sử nhận diện')
      }
      setConfirm(null)
    } catch (err) { setError(errorMessage(err)); setConfirm(null) }
    finally { setBusy(false) }
  }

  return <div className="ai-history-page">
    {toast && <div className="ai-history-toast" role="status"><Flower2 size={17}/><span>{toast}</span><button onClick={() => setToast('')} aria-label="Đóng"><X size={15}/></button></div>}
    <div className="ai-history-toolbar"><div className="ai-history-filters">{flowers.map(([key, label]) => <button key={key || 'all'} className={filter === key ? 'active' : ''} onClick={() => setFilter(key)}>{label}<span>{counts[key]}</span></button>)}</div><div className="ai-history-actions"><button className="ai-history-refresh" onClick={load} disabled={loading}><RefreshCw size={15} className={loading ? 'ai-history-spin' : ''}/> Làm mới</button><button className="ai-history-clear" onClick={() => setConfirm({ all: true })} disabled={!records.length || busy}><Trash2 size={15}/> Xóa toàn bộ lịch sử</button></div></div>
    {error && <div className="alert error">{error}<button className="alert-close" onClick={() => setError('')}><X size={15}/></button></div>}
    {loading ? <div className="empty">Đang tải lịch sử nhận diện…</div> : visible.length ? <div className="ai-history-grid">{visible.map(item => <HistoryCard key={item.id} item={item} onOpen={() => setImage(item)} onDelete={() => setConfirm({ record: item })}/>)}</div> : <div className="empty panel">{records.length ? 'Không có bản ghi phù hợp với loài hoa đã chọn.' : 'Chưa có lịch sử nhận diện AI.'}</div>}
    {confirm && <div className="modal-backdrop" onMouseDown={event => event.target === event.currentTarget && !busy && setConfirm(null)}><div className="modal panel ai-history-confirm" role="dialog" aria-modal="true"><div className="ai-history-delete-icon"><Trash2/></div><h2>{confirm.all ? 'Xóa toàn bộ lịch sử?' : 'Xóa bản ghi này?'}</h2><p>{confirm.all ? 'Thao tác này sẽ xóa vĩnh viễn toàn bộ lịch sử và ảnh nhận diện đã lưu.' : <>Bạn sẽ xóa lịch sử nhận diện <b>#{confirm.record.id}</b> của <b>{flowerName(confirm.record.nhanDuDoan)}</b>. Ảnh đã lưu cũng sẽ bị xóa.</>}</p><div className="modal-actions"><button className="button secondary" onClick={() => setConfirm(null)} disabled={busy}>Hủy</button><button className="button delete-confirm" onClick={remove} disabled={busy}>{busy ? 'Đang xóa…' : 'Xóa vĩnh viễn'}</button></div></div></div>}
    {image && <div className="modal-backdrop ai-history-image-backdrop" onMouseDown={event => event.target === event.currentTarget && setImage(null)}><div className="ai-history-image-modal" role="dialog" aria-modal="true" aria-label={`Ảnh nhận diện ${flowerName(image.nhanDuDoan)}`}><button onClick={() => setImage(null)} aria-label="Đóng ảnh"><X size={21}/></button><img src={imageUrl(image.duongDanAnh)} alt={flowerName(image.nhanDuDoan)} onError={event => { event.currentTarget.style.display = 'none' }}/></div></div>}
  </div>
}

function HistoryCard({ item, onOpen, onDelete }) {
  const [failed, setFailed] = useState(!item.duongDanAnh)
  const confidence = confidenceOf(item)
  useEffect(() => setFailed(!item.duongDanAnh), [item.duongDanAnh])
  return <article className="ai-history-card group"><div className="ai-history-photo">
    {item.duongDanAnh && !failed ? <button className="ai-history-image-button" onClick={onOpen} aria-label={`Phóng to ảnh ${flowerName(item.nhanDuDoan)}`}><img src={imageUrl(item.duongDanAnh)} alt="" onError={() => setFailed(true)}/></button> : <div className="ai-history-image-fallback"><ImageIcon size={38}/></div>}
    <span className={`ai-history-confidence ${confidence >= 60 ? 'good' : 'low'}`}>{confidence.toFixed(1)}%</span><button className="ai-history-delete-one" onClick={onDelete} aria-label="Xóa bản ghi"><Trash2 size={15}/></button>
  </div><div className="ai-history-info"><div className="ai-history-title"><div><h2>{flowerName(item.nhanDuDoan)}</h2><code>{item.nhanDuDoan}</code></div><span>#{item.id}</span></div><div className="ai-history-meta"><User size={14}/><span>{item.nguoiDung?.hoTen || 'Khách vãng lai'}</span></div><div className="ai-history-meta"><Clock size={14}/><span>{dateLabel(item.ngayTao)}</span></div></div></article>
}
