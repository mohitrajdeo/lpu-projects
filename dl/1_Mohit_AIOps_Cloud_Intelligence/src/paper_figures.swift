import Foundation
import CoreGraphics
import CoreText
import PDFKit
import ImageIO
import UniformTypeIdentifiers

let project=URL(fileURLWithPath:CommandLine.arguments[1])
let output=project.appendingPathComponent("research_paper/figures")
try FileManager.default.createDirectory(at:output,withIntermediateDirectories:true)
let report=try JSONSerialization.jsonObject(with:Data(contentsOf:project.appendingPathComponent("research/results.json"))) as! [String:Any]
let datasets=report["datasets"] as! [[String:Any]]
let fontName="TimesNewRomanPSMT"
func text(_ ctx:CGContext,_ string:String,_ x:CGFloat,_ y:CGFloat,_ size:CGFloat=8,_ bold:Bool=false){
    let font=CTFontCreateWithName((bold ? "TimesNewRomanPS-BoldMT" : fontName) as CFString,size,nil)
    let attributes:[NSAttributedString.Key:Any]=[NSAttributedString.Key(kCTFontAttributeName as String):font,NSAttributedString.Key(kCTForegroundColorAttributeName as String):CGColor(gray:0,alpha:1)]
    let line=CTLineCreateWithAttributedString(NSAttributedString(string:string,attributes:attributes));ctx.textPosition=CGPoint(x:x,y:y);CTLineDraw(line,ctx)
}
func line(_ ctx:CGContext,_ a:CGPoint,_ b:CGPoint,_ gray:CGFloat=0,_ width:CGFloat=0.5){ctx.setStrokeColor(CGColor(gray:gray,alpha:1));ctx.setLineWidth(width);ctx.move(to:a);ctx.addLine(to:b);ctx.strokePath()}
func drawPDF(_ name:String,_ width:CGFloat,_ height:CGFloat,_ draw:(CGContext)->Void)throws{
    var rect=CGRect(x:0,y:0,width:width,height:height)
    let url=output.appendingPathComponent(name+".pdf")
    guard let ctx=CGContext(url as CFURL,mediaBox:&rect,nil) else{fatalError("PDF context failed")}
    ctx.beginPDFPage(nil);ctx.setFillColor(CGColor(gray:1,alpha:1));ctx.fill(rect);draw(ctx);ctx.endPDFPage();ctx.closePDF()
    let pdf=PDFDocument(url:url)!,page=pdf.page(at:0)!
    let scale:CGFloat=4;let w=Int(width*scale),h=Int(height*scale)
    let color=CGColorSpaceCreateDeviceRGB();let bitmap=CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,space:color,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
    bitmap.setFillColor(CGColor(gray:1,alpha:1));bitmap.fill(CGRect(x:0,y:0,width:w,height:h));bitmap.scaleBy(x:scale,y:scale);page.draw(with:.mediaBox,to:bitmap)
    let image=bitmap.makeImage()!,png=output.appendingPathComponent(name+".png")
    let destination=CGImageDestinationCreateWithURL(png as CFURL,UTType.png.identifier as CFString,1,nil)!
    CGImageDestinationAddImage(destination,image,nil);CGImageDestinationFinalize(destination)
}
try drawPDF("architecture",252,127){ctx in
    let boxes:[(String,CGFloat,CGFloat)]=[("12 × 4 readings",77,100),("Train-only normalization",77,75),("GRU / TCN / static / ML",77,50),("Own calibrated thresholds",77,25)]
    for (label,x,y) in boxes{
        ctx.setFillColor(CGColor(gray:0.96,alpha:1));ctx.fill(CGRect(x:x-62,y:y-4,width:165,height:18));ctx.setStrokeColor(CGColor(gray:0.3,alpha:1));ctx.stroke(CGRect(x:x-62,y:y-4,width:165,height:18));text(ctx,label,x-55,y+2,8)
    }
    for y in [CGFloat(92),67,42]{line(ctx,CGPoint(x:100,y:y+4),CGPoint(x:100,y:y-3));line(ctx,CGPoint(x:97,y:y),CGPoint(x:100,y:y-3));line(ctx,CGPoint(x:103,y:y),CGPoint(x:100,y:y-3))}
    text(ctx,"Reference fit",187,104,7);text(ctx,"Separate",187,80,7);text(ctx,"validation",187,71,7);text(ctx,"and calibration",187,62,7);text(ctx,"Scores, forecasts",187,34,7);text(ctx,"and evidence",187,25,7)
    text(ctx,"No execution of remediation commands",15,3,7)
}
let keys=["gru_forecaster","tcn_forecaster","static_autoencoder","isolation_forest","one_class_svm","persistence","score_fusion"]
let labels=["GRU","TCN","AE","IF","OCSVM","Persist.","Fusion"]
try drawPDF("balanced_accuracy",252,183){ctx in
    let left:CGFloat=28,bottom:CGFloat=35,plotW:CGFloat=215,plotH:CGFloat=126
    for tick in [0,25,50,75,100]{let y=bottom+CGFloat(tick)/100*plotH;line(ctx,CGPoint(x:left,y:y),CGPoint(x:left+plotW,y:y),0.85);text(ctx,String(tick),5,y-2,7)}
    for (i,key) in keys.enumerated(){
        let x=left+CGFloat(i)*plotW/7+4
        for (d,dataset) in datasets.enumerated(){
            let summary=dataset["summary"] as! [String:[String:Any]],metric=summary[key]!["balanced_accuracy"] as! [String:Double]
            let mean=metric["mean"]!,sd=metric["std_across_seeds"]!
            let barX=x+CGFloat(d)*11,y=bottom+CGFloat(mean)*plotH
            ctx.setFillColor(CGColor(gray:d==0 ? 0.3:0.78,alpha:1));ctx.fill(CGRect(x:barX,y:bottom,width:9,height:CGFloat(mean)*plotH))
            line(ctx,CGPoint(x:barX+4.5,y:max(bottom,y-CGFloat(sd)*plotH)),CGPoint(x:barX+4.5,y:min(bottom+plotH,y+CGFloat(sd)*plotH)),0,0.5)
            for yy in [max(bottom,y-CGFloat(sd)*plotH),min(bottom+plotH,y+CGFloat(sd)*plotH)]{line(ctx,CGPoint(x:barX+2,y:yy),CGPoint(x:barX+7,y:yy),0,0.5)}
        }
        text(ctx,labels[i],x-2,bottom-12,6.8)
    }
    text(ctx,"Balanced accuracy (%)",27,171,8,true)
    ctx.setFillColor(CGColor(gray:0.3,alpha:1));ctx.fill(CGRect(x:38,y:4,width:8,height:7));text(ctx,"Educational CSV",50,4,7)
    ctx.setFillColor(CGColor(gray:0.78,alpha:1));ctx.fill(CGRect(x:143,y:4,width:8,height:7));text(ctx,"Generated dynamics",155,4,7)
    text(ctx,"Mean ± sample SD over three training seeds",33,17,7)
}
print("Generated vector PDF and high-resolution PNG figures.")
