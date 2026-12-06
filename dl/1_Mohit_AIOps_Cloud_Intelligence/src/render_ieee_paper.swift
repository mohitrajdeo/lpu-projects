// Native macOS IEEE-style PDF layout with selectable, embedded-font text.
// This does not claim IEEE PDF eXpress certification or a LaTeX compilation.
import Foundation
import CoreGraphics
import CoreText
import PDFKit

let root=URL(fileURLWithPath:CommandLine.arguments[1])
let folder=root.appendingPathComponent("research_paper")
let input=try JSONSerialization.jsonObject(with:Data(contentsOf:folder.appendingPathComponent("manuscript.json"))) as! [String:Any]
let output=folder.appendingPathComponent("IEEE_Research_Paper.pdf")
var media=CGRect(x:0,y:0,width:612,height:792)
let options=[kCGPDFContextTitle as String:input["title"] as! String,kCGPDFContextAuthor as String:input["author"] as! String,kCGPDFContextCreator as String:"Cloud Telemetry Lab academic manuscript renderer"] as CFDictionary
guard let context=CGContext(output as CFURL,mediaBox:&media,options) else{fatalError("Cannot create PDF")}
let margin:CGFloat=45,columnWidth:CGFloat=252,gap:CGFloat=18,bottom:CGFloat=72,pageTop:CGFloat=738
var page=0,column=0,y:CGFloat=pageTop
var firstPageBodyTop:CGFloat=pageTop
var renderLog:[[String:Any]]=[]
let fontKey=NSAttributedString.Key(kCTFontAttributeName as String)
let paragraphKey=NSAttributedString.Key(kCTParagraphStyleAttributeName as String)
func attributes(_ size:CGFloat=10,_ bold:Bool=false,_ italic:Bool=false,_ alignment:CTTextAlignment = .justified,_ leading:CGFloat=11.6)->[NSAttributedString.Key:Any]{
    let name=bold ? (italic ? "TimesNewRomanPS-BoldItalicMT":"TimesNewRomanPS-BoldMT"):(italic ? "TimesNewRomanPS-ItalicMT":"TimesNewRomanPSMT")
    let font=CTFontCreateWithName(name as CFString,size,nil)
    var align=alignment;var minLine=leading;var maxLine=leading
    let style:CTParagraphStyle=withUnsafePointer(to:&align){alignPointer in
      withUnsafePointer(to:&minLine){minPointer in
        withUnsafePointer(to:&maxLine){maxPointer in
          var settings=[CTParagraphStyleSetting(spec:.alignment,valueSize:MemoryLayout<CTTextAlignment>.size,value:alignPointer),CTParagraphStyleSetting(spec:.minimumLineHeight,valueSize:MemoryLayout<CGFloat>.size,value:minPointer),CTParagraphStyleSetting(spec:.maximumLineHeight,valueSize:MemoryLayout<CGFloat>.size,value:maxPointer)]
          return CTParagraphStyleCreate(&settings,settings.count)
        }
      }
    }
    return [fontKey:font,paragraphKey:style,NSAttributedString.Key(kCTForegroundColorAttributeName as String):CGColor(gray:0,alpha:1)]
}
func measured(_ text:String,_ width:CGFloat,_ attrs:[NSAttributedString.Key:Any])->CGFloat{
    let string=NSAttributedString(string:text,attributes:attrs)
    let frame=CTFramesetterCreateWithAttributedString(string)
    let size=CTFramesetterSuggestFrameSizeWithConstraints(frame,CFRange(location:0,length:0),nil,CGSize(width:width,height:10000),nil)
    return ceil(size.height)+2
}
func draw(_ text:String,_ rect:CGRect,_ attrs:[NSAttributedString.Key:Any])->Int{
    let string=NSAttributedString(string:text,attributes:attrs)
    let setter=CTFramesetterCreateWithAttributedString(string)
    let path=CGPath(rect:rect,transform:nil)
    let frame=CTFramesetterCreateFrame(setter,CFRange(location:0,length:0),path,nil)
    CTFrameDraw(frame,context)
    return CTFrameGetVisibleStringRange(frame).length
}
func newPage(){if page>0{context.endPDFPage()};context.beginPDFPage(nil);page+=1;column=0;y=pageTop}
func nextColumn(){if column==0{column=1;y=page==1 ? firstPageBodyTop:pageTop}else{newPage()}}
func space(_ height:CGFloat){if y-height<bottom{nextColumn()}}
func paragraph(_ text:String,_ attrs:[NSAttributedString.Key:Any]=attributes(),_ before:CGFloat=0,_ after:CGFloat=4,_ keep:CGFloat=0){
    let height=measured(text,columnWidth,attrs)
    if y-before-min(height,30)-keep<bottom{nextColumn()}
    y-=before
    var remaining=text as NSString
    while remaining.length>0{
        let fullHeight=measured(remaining as String,columnWidth,attrs)
        if fullHeight<=y-bottom{
            let used=draw(remaining as String,CGRect(x:margin+CGFloat(column)*(columnWidth+gap),y:y-fullHeight,width:columnWidth,height:fullHeight),attrs)
            if used<remaining.length{fatalError("Text block did not fit measured frame")}
            y-=fullHeight+after;break
        }else{
            let available=y-bottom
            if available<26{nextColumn();continue}
            let string=NSAttributedString(string:remaining as String,attributes:attrs)
            let setter=CTFramesetterCreateWithAttributedString(string)
            var frameHeight=available
            let probe=CTFramesetterCreateFrame(setter,CFRange(location:0,length:0),CGPath(rect:CGRect(x:0,y:0,width:columnWidth,height:available),transform:nil),nil)
            let proposed=CTFrameGetVisibleStringRange(probe).length
            if proposed>0 && proposed<remaining.length {
                let tail=remaining.substring(from:proposed)
                if measured(tail,columnWidth,attrs)<17 {frameHeight=max(26,available-12)}
            }
            let used=draw(remaining as String,CGRect(x:margin+CGFloat(column)*(columnWidth+gap),y:y-frameHeight,width:columnWidth,height:frameHeight),attrs)
            if used==0{nextColumn();continue}
            remaining=remaining.substring(from:used) as NSString
            nextColumn()
        }
    }
}
func centeredWide(_ text:String,_ size:CGFloat,_ bold:Bool=false,_ leading:CGFloat=14,_ after:CGFloat=4){
    let attrs=attributes(size,bold,false,.center,leading)
    let height=measured(text,522,attrs)
    _=draw(text,CGRect(x:margin,y:y-height,width:522,height:height),attrs);y-=height+after
}
func horizontal(_ x:CGFloat,_ yy:CGFloat,_ width:CGFloat,_ thickness:CGFloat=0.5){context.setLineWidth(thickness);context.setStrokeColor(CGColor(gray:0,alpha:1));context.move(to:CGPoint(x:x,y:yy));context.addLine(to:CGPoint(x:x+width,y:yy));context.strokePath()}
func drawTable(_ b:[String:Any],_ number:Int){
    let roman=["I","II","III","IV"][number-1]
    let caption="TABLE \(roman)\n"+(b["caption"] as! String).uppercased()
    let captionAttrs=attributes(8,false,false,.center,9.3)
    let headers=b["headers"] as! [String],rows=b["rows"] as! [[String]]
    let widths:[CGFloat]=headers.count==4 ? [47,102,42,61]:(headers.count==3 ? [63,91,98]:[126,126])
    let ordinary=attributes(8,false,false,.left,9.5),headerAttrs=attributes(8,true,false,.left,9.5)
    let all=[headers]+rows
    let heights=all.enumerated().map{rowIndex,row in zip(row,widths).map{measured($0.0,$0.1-5,rowIndex==0 ? headerAttrs:ordinary)}.max()!+5}
    let captionHeight=measured(caption,columnWidth,captionAttrs)
    space(captionHeight+heights.reduce(0,+)+10)
    let x=margin+CGFloat(column)*(columnWidth+gap)
    _=draw(caption,CGRect(x:x,y:y-captionHeight,width:columnWidth,height:captionHeight),captionAttrs);y-=captionHeight+3
    horizontal(x,y,columnWidth,0.7)
    for (i,row) in all.enumerated(){
      let h=heights[i];var offset:CGFloat=0
      for (text,width) in zip(row,widths){
        _=draw(text,CGRect(x:x+offset+2,y:y-h+2,width:width-5,height:h-4),i==0 ? headerAttrs:ordinary);offset+=width
      }
      y-=h;if i==0{horizontal(x,y,columnWidth,0.4)}
    }
    horizontal(x,y,columnWidth,0.7);y-=9
}
newPage()
centeredWide(input["title"] as! String,24,false,26,9)
centeredWide(input["author"] as! String,11,false,13,4)
centeredWide((input["affiliation"] as! [String]).joined(separator:"\n"),10,false,11.5,12)
let firstBodyTop=y
firstPageBodyTop=y
paragraph("Abstract—"+(input["abstract"] as! String),attributes(9,true,false,.justified,10.3),0,7)
paragraph("Index Terms—time-series anomaly detection, causal forecasting, cloud telemetry, score fusion, threshold calibration.",attributes(9,true,true,.justified,10.3),0,8)
var sections=0,subsections=0,tables=0,figures=0
// The second column on page one must start below the full-width author block.
// nextColumn ordinarily uses pageTop; adjust it through a custom page-aware flow.
let blocks=input["blocks"] as! [[String:Any]]
for (index,b) in blocks.enumerated(){
    let oldPage=page,oldColumn=column
    let kind=b["kind"] as! String
    if kind=="h1"{
        sections+=1;subsections=0
        let roman=["I","II","III","IV","V","VI","VII","VIII"][sections-1]
        paragraph("\(roman). "+(b["text"] as! String).uppercased(),attributes(10,false,false,.center,11.6),7,4,24)
    }else if kind=="h2"{
        subsections+=1
        paragraph(String(UnicodeScalar(64+subsections)!)+". "+(b["text"] as! String),attributes(10,false,true,.left,11.6),5,3,24)
    }else if kind=="p"{paragraph(b["text"] as! String)}
    else if kind=="equation"{paragraph(b["text"] as! String,attributes(9,false,true,.center,11),4,6)}
    else if kind=="table"{tables+=1;drawTable(b,tables)}
    else if kind=="figure"{
        figures+=1;let name=b["name"] as! String
        let height:CGFloat=name=="architecture" ? 127:183
        let caption="Fig. \(figures). "+(b["caption"] as! String)
        let attrs=attributes(8,false,false,.justified,9.3),captionHeight=measured(caption,columnWidth,attributes(8,false,false,.justified,9.3))
        space(height+captionHeight+11)
        let x=margin+CGFloat(column)*(columnWidth+gap)
        let document=CGPDFDocument(folder.appendingPathComponent("figures/\(name).pdf") as CFURL)!,figure=document.page(at:1)!
        context.saveGState();context.translateBy(x:x,y:y-height);context.drawPDFPage(figure);context.restoreGState();y-=height+4
        _=draw(caption,CGRect(x:x,y:y-captionHeight,width:columnWidth,height:captionHeight),attrs);y-=captionHeight+7
    }
    renderLog.append(["block":index,"kind":kind,"start_page":oldPage,"start_column":oldColumn,"end_page":page,"end_column":column])
}
paragraph("REFERENCES",attributes(10,false,false,.center,11.6),7,5,20)
for reference in input["references"] as! [[String:Any]]{
    paragraph("[\(reference["number"]!)] "+(reference["text"] as! String),attributes(8,false,false,.justified,9.5),0,4)
}
context.endPDFPage();context.closePDF()
let document=PDFDocument(url:output)!
let validation:[String:Any]=["page_count":document.pageCount,"page_size_points":[612,792],"body_font":"TimesNewRomanPSMT","body_font_size_pt":10,"column_width_pt":252,"column_gap_pt":18,"first_body_top":firstBodyTop,"blocks_rendered":blocks.count,"final_column":column,"final_y":y,"render_log":renderLog,"renderer":"Native CoreText/CoreGraphics; IEEE-style layout, not PDF eXpress certified"]
try JSONSerialization.data(withJSONObject:validation,options:[.prettyPrinted,.sortedKeys]).write(to:folder.appendingPathComponent("layout_validation.json"))
if document.pageCount>6 {fatalError("Paper exceeds the six-page limit; shorten the manuscript before packaging.")}
print("Rendered",document.pageCount,"pages:",output.path)
